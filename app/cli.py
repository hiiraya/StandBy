import shutil
from datetime import date, timedelta
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import inspect as sa_inspect
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import (
    ActivityLog,
    Attendance,
    ChecklistItem,
    ChecklistReport,
    Equipment,
    IncidentReport,
    MemberIdSequence,
    Notification,
    ScheduleAssignment,
    ScheduleEvent,
    User,
    notify,
)
from app.models.checklist import report_items
from app.models.incident import (
    PRIORITY_CRITICAL,
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_MEDIUM,
)
from app.models.schedule import (
    ROLE_ASSIST,
    ROLE_LD,
    ROLE_OBSERVER,
    STATUS_CONFIRMED,
    STATUS_DECLINED,
    STATUS_DRAFT,
    STATUS_PENDING,
)
from app.constants import (
    DEFAULT_MEMBER_PASSWORD,
    LOCATIONS,
    MAX_GRADUATION_YEAR,
    MIN_GRADUATION_YEAR,
)
from app.services import allocate_member_id
from app.utils import to_pht, utcnow

DEMO_PASSWORD = "standby123"

# (member_id, firstname, lastname, is_admin, birthday, contact number)
# All 2025 demo accounts share the same annual suffix sequence across roles.
DEMO_USERS = [
    ("2025-2-00001", "Maria", "Santos", True, date(1990, 5, 14), "+63 917 555 0101"),
    ("2025-1-00002", "Noel", "Reyes", False, date(1994, 9, 2), "+63 917 555 0102"),
    ("2025-1-00003", "Carlo", "Dizon", False, date(1991, 1, 26), "+63 917 555 0103"),
    ("2025-1-00004", "Joy", "Villanueva", False, date(1996, 7, 8), "+63 917 555 0104"),
    ("2025-1-00005", "Tim", "Bautista", False, date(1989, 11, 19), "+63 917 555 0105"),
    ("2025-1-00006", "Aia", "Mendoza", False, date(1995, 3, 11), "+63 917 555 0106"),
    ("2025-1-00007", "Renz", "Cruz", False, date(1992, 12, 4), "+63 917 555 0107"),
    ("2025-1-00008", "Kim", "Navarro", False, date(1997, 6, 23), "+63 917 555 0108"),
    ("2025-1-00009", "Paolo", "Garcia", False, date(1988, 8, 30), "+63 917 555 0109"),
    ("2025-1-00010", "Bea", "Lim", False, date(1993, 4, 17), "+63 917 555 0110"),
    ("2025-1-00011", "Ferdie", "Ocampo", False, date(1990, 10, 9), "+63 917 555 0111"),
    ("2025-1-00012", "Liza", "Ramos", False, date(1998, 2, 28), "+63 917 555 0112"),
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

# (offset, hour, title, service slot, venue, LD, assist, observer, published)
# Two Sunday runs intentionally share a date so both the admin and member
# calendars demonstrate that Main/Mid rosters are independent service slots.
DEMO_EVENTS = [
    (2, 8, "Sunday Service", "Main slot", "COG Dasma", "2025-1-00002", "2025-1-00003", "2025-1-00004", True),
    (2, 10, "Sunday Service", "Mid slot", "COG Dasma", "2025-1-00006", "2025-1-00007", "2025-1-00008", True),
    (4, 9, "Sunday Service", "Main slot", "COG Silang", "2025-1-00006", "2025-1-00007", "2025-1-00008", True),
    (7, 14, "Midweek Rehearsal", "Main slot", "COG Dasma", "2025-1-00008", "2025-1-00009", None, True),
    (9, 8, "Sunday Service", "Main slot", "COG Dasma", "2025-1-00003", "2025-1-00004", "2025-1-00005", False),
    (9, 10, "Sunday Service", "Mid slot", "COG Dasma", "2025-1-00010", "2025-1-00011", "2025-1-00012", False),
    (11, 9, "Sunday Service", "Main slot", "COG Silang", "2025-1-00007", "2025-1-00006", None, False),
    (-7, 8, "Sunday Service", "Main slot", "COG Dasma", "2025-1-00010", "2025-1-00011", "2025-1-00012", True),
]

# (priority, title, location, description, reporter)
DEMO_INCIDENTS = [
    (PRIORITY_CRITICAL, "Main dimmer rack tripped", "COG Dasma",
     "Par cans on channel 12-16 went dark mid-worship. Rack reset brought them back "
     "but channel 14 keeps dropping.", "2025-1-00002"),
    (PRIORITY_HIGH, "Only one working gooseneck", "COG Silang",
     "The second pulpit light is dead. We borrowed one from storage but it is not "
     "mounted properly.", "2025-1-00006"),
    (PRIORITY_MEDIUM, "XLR cable intermittent", "COG Dasma",
     "Channel 3 on the snake cuts out when the cable is moved near the stage lip.",
     "2025-1-00003"),
    (PRIORITY_LOW, "Spare gel sheets running low", "COG Dasma",
     "Down to two sheets of CTB. Still enough for this month.", "2025-1-00004"),
]


def _count(pk_column):
    return db.session.scalar(db.select(db.func.count(pk_column))) or 0


def _create_users():
    users = {}
    for index, user_row in enumerate(DEMO_USERS):
        member_id, firstname, lastname, is_admin, birthday, phone_number = user_row
        user = db.session.scalar(db.select(User).where(User.member_id == member_id))
        if user is None:
            user = User(
                member_id=member_id,
                firstname=firstname,
                lastname=lastname,
                email=f"{firstname}.{lastname}@standby.example".lower(),
                password_hash=generate_password_hash(DEMO_PASSWORD),
                is_admin=is_admin,
                location=LOCATIONS[index % len(LOCATIONS)],
                birthday=birthday,
                phone_number=phone_number,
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
    admin = users["2025-2-00001"]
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
    # Event days are local wall-clock times, so anchor them on PHT "today".
    local_now = to_pht(now).replace(tzinfo=None)
    for days, hour, title, slot_name, venue, ld, assist, observer, published in DEMO_EVENTS:
        start = (local_now + timedelta(days=days)).replace(
            hour=hour, minute=0, second=0, microsecond=0
        )
        event = ScheduleEvent(
            title=title,
            slot_name=slot_name,
            starts_at=start,
            venue=venue,
            notes="",
            created_by_id=users["2025-2-00001"].id,
            created_at=now,
        )
        db.session.add(event)
        db.session.flush()

        rows = [
            (ROLE_LD, users[ld]),
            (ROLE_ASSIST, users[assist]),
        ]
        if observer:
            rows.append((ROLE_OBSERVER, users[observer]))

        # Draft days stay invisible to members until published.
        if published:
            event.published_at = now - timedelta(days=1)

        status = STATUS_PENDING if published else STATUS_DRAFT
        assignments = []
        for role, member in rows:
            assignment = ScheduleAssignment(
                event_id=event.event_id,
                user_id=member.id,
                role=role,
                status=status,
            )
            assignments.append(assignment)
            db.session.add(assignment)

        # A spread of answers so the demo shows every state.
        if published:
            if days < 0:
                assignments[0].status = STATUS_CONFIRMED
                assignments[1].status = STATUS_DECLINED
                assignments[1].reason = "Was out of town; admin swapped me out."
                assignments[0].responded_at = now - timedelta(days=8)
                assignments[1].responded_at = now - timedelta(days=8)
            elif days == 2:
                assignments[0].status = STATUS_CONFIRMED
                assignments[0].responded_at = now - timedelta(hours=6)
            elif days == 4:
                if len(assignments) > 1:
                    assignments[1].status = STATUS_DECLINED
                    assignments[1].reason = "Family commitment in the morning."
                    assignments[1].responded_at = now - timedelta(hours=2)

            for assignment in assignments:
                if assignment.status == STATUS_PENDING:
                    notify(
                        assignment.user_id,
                        f"You are scheduled as {assignment.role} for {event.schedule_label} on "
                        f"{start:%b %d, %Y}. Please confirm.",
                        f"/my-schedule?date={start.date().isoformat()}",
                    )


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


def _create_activity(users, now):
    """A short history for the overview's admin-activity panel."""
    admin = users["2025-2-00001"]
    entries = (
        (14, "published", "Sunday First Service (3 crew asked to confirm)", "/admin/schedule"),
        (52, "swapped", "Light Assist on Sunday Service (COG Silang): Noel Reyes → Joy Villanueva", "/admin/schedule"),
        (140, "resolved", 'Incident "Only one working gooseneck" (High, COG Silang)', "/admin/incidents"),
        (320, "added a member", "Mark Aquino (2025-1-00010) · COG Trece", "/members"),
        (1500, "removed", "Midweek Rehearsal on the 12th", "/admin/schedule"),
    )
    for minutes, action, detail, link in entries:
        db.session.add(
            ActivityLog(
                actor_id=admin.id,
                action=action,
                detail=detail,
                link=link,
                created_at=now - timedelta(minutes=minutes),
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

    if _count(ActivityLog.log_id) == 0:
        _create_activity(users, now)

    db.session.commit()

    click.echo(f"Demo data ready. Sign in with {DEMO_USERS[0][0]} / {DEMO_PASSWORD}")


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------


def _create_account(
    graduation_year, firstname, lastname, email, password, is_admin, must_change=True
):
    """Insert one account, raising ClickException on bad or duplicate input.

    ``must_change`` is on by default: an admin typed this password, so the
    member should replace it the first time they sign in.
    """
    firstname = firstname.strip()
    lastname = lastname.strip()
    email = email.strip().lower()

    if not all((firstname, lastname, email)):
        raise click.ClickException("Names and email are all required.")
    if len(password) < 8:
        raise click.ClickException("Password must be at least 8 characters.")

    existing = db.session.scalar(db.select(User).where(User.email == email))
    if existing:
        raise click.ClickException(f"'{email}' is already in use by another account.")

    try:
        member_id = allocate_member_id(graduation_year, is_admin)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    user = User(
        member_id=member_id,
        firstname=firstname,
        lastname=lastname,
        email=email,
        password_hash=generate_password_hash(password),
        is_admin=is_admin,
        must_change_password=must_change,
    )
    db.session.add(user)
    db.session.commit()

    role = "Administrator" if is_admin else "Member"
    click.echo(f"{role} account created: {member_id} ({firstname} {lastname})")
    if must_change:
        click.echo("They will be asked to set their own password on first sign-in.")
    return user


@click.command("create-user")
@click.option(
    "--graduation-year",
    type=click.IntRange(MIN_GRADUATION_YEAR, MAX_GRADUATION_YEAR),
    help="Graduation year used to issue the permanent member ID.",
)
@click.option("--first-name", help="First name.")
@click.option("--last-name", help="Last name.")
@click.option("--email", help="Email address.")
@click.option(
    "--password",
    help="Password (8+ characters). Omit to be prompted without echoing.",
)
@click.option("--admin", is_flag=True, help="Make this account an administrator.")
@click.option(
    "--no-force-change",
    is_flag=True,
    help="Keep the password as given; do not ask for a new one on first sign-in.",
)
@with_appcontext
def create_user_command(
    graduation_year, first_name, last_name, email, password, admin, no_force_change
):
    """Create a single account and issue its next permanent member ID.

    Prompts for anything you leave out, so it works interactively or scripted:

        flask --app run.py create-user --admin

        flask --app run.py create-user --graduation-year 2025 --first-name Noel --last-name Reyes --email noel@example.com

    The final ID is assigned automatically. Sign in with that ID and the
    password you set; the member then chooses their own password unless you
    pass --no-force-change.
    """
    year_type = click.IntRange(MIN_GRADUATION_YEAR, MAX_GRADUATION_YEAR)
    graduation_year = graduation_year or click.prompt("Graduation year", type=year_type)
    first_name = first_name or click.prompt("First name")
    last_name = last_name or click.prompt("Last name")
    email = email or click.prompt("Email")
    if password is None:
        password = click.prompt(
            "Password (at least 8 characters)",
            default=DEFAULT_MEMBER_PASSWORD,
            show_default=True,
            confirmation_prompt=True,
        )

    _create_account(
        graduation_year, first_name, last_name, email, password, admin,
        must_change=not no_force_change,
    )


@click.command("create-admin")
@with_appcontext
def create_admin_command():
    """Create an administrator account with an automatically issued ID."""
    year_type = click.IntRange(MIN_GRADUATION_YEAR, MAX_GRADUATION_YEAR)
    graduation_year = click.prompt("Graduation year", type=year_type)
    first_name = click.prompt("First name")
    last_name = click.prompt("Last name")
    email = click.prompt("Email")
    password = click.prompt("Password (at least 8 characters)", confirmation_prompt=True)

    _create_account(
        graduation_year, first_name, last_name, email, password, True,
        must_change=False,
    )


# ---------------------------------------------------------------------------
# Reset
# ---------------------------------------------------------------------------

# Child tables first so foreign keys stay satisfied while rows are removed.
DELETE_ORDER = (
    ("activity_log", ActivityLog),
    ("notification", Notification),
    ("checklist_report_item", report_items),
    ("schedule_assignment", ScheduleAssignment),
    ("incident_report", IncidentReport),
    ("checklist_report", ChecklistReport),
    ("attendance", Attendance),
    ("schedule_event", ScheduleEvent),
    ("checklist_item", ChecklistItem),
    ("equipment", Equipment),
    ("member_id_sequence", MemberIdSequence),
    ("user", User),
)

UPLOAD_DIRS = ("uploads/checklist", "uploads/incidents", "uploads/avatars")


@click.command("reset-db")
@click.option("--yes", "-y", is_flag=True, help="Skip the confirmation prompt.")
@click.option(
    "--keep-uploads",
    is_flag=True,
    help="Leave uploaded photos on disk (they are removed by default).",
)
@with_appcontext
def reset_db_command(yes, keep_uploads):
    """Delete every row and uploaded photo, keeping the schema intact.

    Use this to clear out your own test data before starting over. The tables
    and migrations stay in place, so you can sign in straight away with a new
    account, or run `seed-demo` for sample data.
    """
    existing_tables = set(sa_inspect(db.engine).get_table_names())
    counts = {}

    for name, model in DELETE_ORDER:
        if name not in existing_tables:
            continue
        if name == "checklist_report_item":
            count = db.session.scalar(db.select(db.func.count()).select_from(model))
        else:
            count = db.session.scalar(
                db.select(db.func.count(getattr(model, list(model.__table__.c)[0].name)))
            )
        counts[name] = count or 0

    total = sum(counts.values())
    upload_dir = Path(current_app.instance_path)
    files = [
        path
        for subdir in UPLOAD_DIRS
        for path in (upload_dir / subdir).glob("*")
        if path.is_file()
    ]

    click.echo(f"About to delete {total} row(s) from {len(counts)} table(s).")
    for name, count in counts.items():
        click.echo(f"  {name:24s} {count}")
    click.echo(
        f"  {'uploaded photos':24s} {len(files)}"
        + (" (kept)" if keep_uploads else " (deleted)")
    )

    if total == 0 and not files:
        click.echo("Nothing to reset — the database is already empty.")
        return

    if not yes and not click.confirm("This cannot be undone. Continue?", default=False):
        raise click.ClickException("Reset cancelled. Nothing was changed.")

    for name, model in DELETE_ORDER:
        if name in existing_tables:
            db.session.execute(db.delete(model))

    # Reset SQLite's autoincrement counters so IDs start from 1 again.
    if db.engine.dialect.name == "sqlite":
        try:
            db.session.execute(db.text("DELETE FROM sqlite_sequence"))
        except Exception:  # table only exists once an AUTOINCREMENT column is used
            pass

    db.session.commit()

    if not keep_uploads:
        for subdir in UPLOAD_DIRS:
            folder = upload_dir / subdir
            if folder.exists():
                shutil.rmtree(folder)
                folder.mkdir(parents=True, exist_ok=True)

    click.echo("Done. The database is clean.")
    click.echo(
        "Next: `flask --app run.py create-user --admin` for a fresh administrator, "
        "or `flask --app run.py seed-demo` for sample data."
    )
