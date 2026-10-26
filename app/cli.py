from datetime import timedelta

import click
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import (
    Attendance,
    ChecklistItem,
    Equipment,
    IncidentReport,
    ScheduleAssignment,
    ScheduleEvent,
    User,
)
from app.models.incident import (
    PRIORITY_CRITICAL,
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_MEDIUM,
)
from app.models.schedule import ROLE_ASSIST, ROLE_LD, STATUS_CONFIRMED, STATUS_DECLINED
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

# (offset in days, hour, title, venue, LD member id, assist member id)
DEMO_EVENTS = [
    (2, 8, "Sunday First Service", "COG Dasma-Main", "SB-002", "SB-003"),
    (2, 16, "Sunday Second Service", "COG Dasma-Main", "SB-004", "SB-005"),
    (3, 9, "Sunday Service", "COG Silang", "SB-006", "SB-007"),
    (9, 14, "Midweek Rehearsal", "COG Dasma-Main", "SB-008", "SB-009"),
    (-7, 8, "Sunday First Service", "COG Dasma-Main", "SB-010", "SB-011"),
]

# (priority, title, location, description, reporter)
DEMO_INCIDENTS = [
    (PRIORITY_CRITICAL, "Main dimmer rack tripped", "COG Dasma-Main",
     "Par cans on channel 12-16 went dark mid-worship. Rack reset brought them back "
     "but channel 14 keeps dropping.", "SB-002"),
    (PRIORITY_HIGH, "Only one working gooseneck", "COG Silang",
     "The second pulpit light is dead. We borrowed one from storage but it is not "
     "mounted properly.", "SB-006"),
    (PRIORITY_MEDIUM, "XLR cable intermittent", "COG Dasma-Main",
     "Channel 3 on the snake cuts out when the cable is moved near the stage lip.",
     "SB-003"),
    (PRIORITY_LOW, "Spare gel sheets running low", "COG Dasma-Main",
     "Down to two sheets of CTB. Still enough for this month.", "SB-004"),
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


def _create_events(users, now):
    for days, hour, title, venue, ld, assist in DEMO_EVENTS:
        start = (now + timedelta(days=days)).replace(
            hour=hour, minute=0, second=0, microsecond=0
        )
        event = ScheduleEvent(
            title=title,
            starts_at=start,
            venue=venue,
            notes="",
            created_by_id=users["SB-001"].id,
            created_at=now,
        )
        db.session.add(event)
        db.session.flush()

        director = users[ld]
        assist_user = users[assist]

        first = ScheduleAssignment(
            event_id=event.event_id, user_id=director.id, role=ROLE_LD
        )
        second = ScheduleAssignment(
            event_id=event.event_id, user_id=assist_user.id, role=ROLE_ASSIST
        )

        # A spread of responses so the demo shows every state.
        if days < 0:
            first.status = STATUS_CONFIRMED
            second.status = STATUS_DECLINED
            second.reason = "Was out of town; admin swapped me out."
            first.responded_at = second.responded_at = now - timedelta(days=8)
        elif days == 2:
            first.status = STATUS_CONFIRMED
            first.responded_at = now - timedelta(hours=6)
        elif days == 3:
            second.status = STATUS_DECLINED
            second.reason = "Family commitment in the morning."
            second.responded_at = now - timedelta(hours=2)

        db.session.add_all([first, second])


def _create_incidents(users, now):
    for priority, title, location, description, reporter in DEMO_INCIDENTS:
        db.session.add(
            IncidentReport(
                title=title,
                priority=priority,
                location=location,
                description=description,
                reported_by_id=users[reporter].id,
                created_at=now - timedelta(hours=len(title) % 20 + 1),
            )
        )


@click.command("seed-demo")
@click.option(
    "--force",
    is_flag=True,
    help="Add any missing demo rows even if the database already has data.",
)
@with_appcontext
def seed_demo_command(force):
    """Fill the database with sample crew, attendance, checklist, gear, schedule, and incidents."""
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

    if _count(ScheduleEvent.event_id) == 0:
        _create_events(users, now)

    if _count(IncidentReport.report_id) == 0:
        _create_incidents(users, now)

    db.session.commit()

    click.echo(f"Demo data ready. Sign in with {DEMO_USERS[0][0]} / {DEMO_PASSWORD}")
