from datetime import timedelta

import click
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Attendance, ChecklistItem, Equipment, ScheduleCue, User
from app.utils import utcnow

DEMO_PASSWORD = "standby123"

# (member_id, firstname, lastname, is_admin)
DEMO_USERS = [
    ("SB-001", "Maria", "Santos", True),
    ("SB-002", "Noel", "Reyes", False),
    ("SB-003", "Carlo", "Dizon", False),
    ("SB-004", "Joy", "Villanueva", False),
    ("SB-005", "Tim", "Bautista", False),
    ("SB-006", "Aia", "Mendoza", False),
    ("SB-007", "Renz", "Cruz", False),
    ("SB-008", "Kim", "Navarro", False),
    ("SB-009", "Paolo", "Garcia", False),
    ("SB-010", "Bea", "Lim", False),
    ("SB-011", "Ferdie", "Ocampo", False),
    ("SB-012", "Liza", "Ramos", False),
]

DEMO_CHECKLIST = [
    "Stage plot printed",
    "Input list confirmed with video team",
    "Console firmware checked",
    "Snake lines labelled",
    "Mics patched and tested",
    "DI boxes placed",
    "In-ear monitors charged",
    "Batteries swapped on wireless packs",
    "Frequency scan completed",
    "Backline power verified",
    "Stage clear of cables",
    "Monitors positioned",
    "Lighting cues loaded",
    "Spare cables on deck",
    "Talkback working",
    "Soundcheck with worship team",
    "Recordings armed",
    "Setlist shared with crew",
    "Doors-open announcement ready",
    "Ushers briefed",
    "Safety walkthrough done",
    "Green room stocked",
    "Post-service teardown list posted",
    "Van loading plan confirmed",
]

# (name, quantity, status) — totals: 150 units, 142 checked out, 1 flagged.
DEMO_EQUIPMENT = [
    ("XLR Cable (25 ft)", 48, Equipment.CHECKED_OUT),
    ("LED Par Can", 24, Equipment.CHECKED_OUT),
    ("DMX Cable (10 ft)", 20, Equipment.CHECKED_OUT),
    ("Mic Stand", 18, Equipment.CHECKED_OUT),
    ("Wireless Handheld Mic", 12, Equipment.CHECKED_OUT),
    ("DI Box", 12, Equipment.CHECKED_OUT),
    ("Power Strip", 8, Equipment.CHECKED_OUT),
    ("Gaffer Tape Roll", 5, Equipment.IN_STORAGE),
    ("Spare Batteries (AA 4-pack)", 2, Equipment.IN_STORAGE),
    ("Fog Machine", 1, Equipment.MAINTENANCE),
]

DEMO_CUES = [
    (14, "Cue 04: Opening Moonlight"),
    (26, "Sunday Rehearsal Load-In"),
    (50, "Cue 01: Pre-Service Countdown"),
]


def _count(pk_column):
    return db.session.scalar(db.select(db.func.count(pk_column))) or 0


def _create_users():
    users = {}
    for member_id, firstname, lastname, is_admin in DEMO_USERS:
        user = db.session.scalar(db.select(User).where(User.member_id == member_id))
        if user is None:
            user = User(
                member_id=member_id,
                firstname=firstname,
                lastname=lastname,
                email=f"{firstname}.{lastname}@standby.example".lower(),
                password_hash=generate_password_hash(DEMO_PASSWORD),
                is_admin=is_admin,
            )
            db.session.add(user)
        users[member_id] = user
    db.session.flush()
    return users


def _create_attendance(users, now):
    """Nine crew on board, three already checked out."""
    members = list(users.values())
    for index, user in enumerate(members):
        if index < 9:
            record = Attendance(
                user_id=user.id,
                checked_in_at=now - timedelta(minutes=40 + index * 5),
            )
        else:
            record = Attendance(
                user_id=user.id,
                checked_in_at=now - timedelta(hours=6 + index),
                checked_out_at=now - timedelta(hours=2 + index),
            )
        db.session.add(record)


def _create_checklist(users, now):
    """Twenty-four items, eighteen already signed off."""
    admin = users["SB-001"]
    for index, label in enumerate(DEMO_CHECKLIST):
        done = index < 18
        db.session.add(
            ChecklistItem(
                label=label,
                is_done=done,
                completed_by_id=admin.id if done else None,
                completed_at=now - timedelta(minutes=90 - index * 4) if done else None,
            )
        )


def _create_equipment():
    for name, quantity, status in DEMO_EQUIPMENT:
        db.session.add(Equipment(name=name, quantity=quantity, status=status))


def _create_cues(now):
    for hours, title in DEMO_CUES:
        db.session.add(
            ScheduleCue(title=title, starts_at=now + timedelta(hours=hours))
        )


@click.command("seed-demo")
@click.option(
    "--force",
    is_flag=True,
    help="Add any missing demo rows even if the database already has data.",
)
@with_appcontext
def seed_demo_command(force):
    """Fill the database with sample crew, attendance, checklist, gear, and cues."""
    has_users = _count(User.id)
    has_equipment = _count(Equipment.equipment_id)

    if (has_users or has_equipment) and not force:
        raise click.ClickException(
            "This database already has data. Re-run with --force to top up "
            "the missing demo tables, or use a fresh database."
        )

    now = utcnow()
    users = _create_users()

    if _count(Attendance.attendance_id) == 0:
        _create_attendance(users, now)

    if _count(ChecklistItem.checklist_item_id) == 0:
        _create_checklist(users, now)

    if _count(Equipment.equipment_id) == 0:
        _create_equipment()

    if _count(ScheduleCue.cue_id) == 0:
        _create_cues(now)

    db.session.commit()

    click.echo(f"Demo data ready. Sign in with {DEMO_USERS[0][0]} / {DEMO_PASSWORD}")
