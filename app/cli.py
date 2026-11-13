import re
import shutil
from calendar import monthrange
from datetime import date, datetime, time, timedelta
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
from app.utils import today_pht, utcnow

DEMO_PASSWORD = "standby123"


class CalendarMonth(click.ParamType):
    """Click type for a calendar month entered as ``YYYY-MM``."""

    name = "YYYY-MM"

    def convert(self, value, param, ctx):
        if isinstance(value, date):
            return value.replace(day=1)
        raw_value = (value or "").strip()
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", raw_value):
            self.fail("Use a month in YYYY-MM format, for example 2026-11.", param, ctx)
        parsed = datetime.strptime(raw_value, "%Y-%m").date()
        if not 2000 <= parsed.year <= 2100:
            self.fail("Choose a calendar year from 2000 to 2100.", param, ctx)
        return parsed.replace(day=1)


CALENDAR_MONTH = CalendarMonth()


# (member_id, firstname, lastname, is_admin, birthday, contact number)
# IDs use the assigned satellite code and its own yearly four-digit sequence.
DEMO_USERS = [
    ("2025-1-0001", "Maria", "Santos", True, date(1990, 5, 14), "+63 917 555 0101"),
    ("2025-2-0001", "Noel", "Reyes", False, date(1994, 9, 2), "+63 917 555 0102"),
    ("2025-3-0001", "Carlo", "Dizon", False, date(1991, 1, 26), "+63 917 555 0103"),
    ("2025-4-0001", "Joy", "Villanueva", False, date(1996, 7, 8), "+63 917 555 0104"),
    ("2025-1-0002", "Tim", "Bautista", False, date(1989, 11, 19), "+63 917 555 0105"),
    ("2025-2-0002", "Aia", "Mendoza", False, date(1995, 3, 11), "+63 917 555 0106"),
    ("2025-3-0002", "Renz", "Cruz", False, date(1992, 12, 4), "+63 917 555 0107"),
    ("2025-4-0002", "Kim", "Navarro", False, date(1997, 6, 23), "+63 917 555 0108"),
    ("2025-1-0003", "Paolo", "Garcia", False, date(1988, 8, 30), "+63 917 555 0109"),
    ("2025-2-0003", "Bea", "Lim", False, date(1993, 4, 17), "+63 917 555 0110"),
    ("2025-3-0003", "Ferdie", "Ocampo", False, date(1990, 10, 9), "+63 917 555 0111"),
    ("2025-4-0003", "Liza", "Ramos", False, date(1998, 2, 28), "+63 917 555 0112"),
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

# (hour, title, service slot, venue, LD, assist, observer)
# These runs are repeated on every Sunday in the month chosen for demo data.
# Dasma deliberately has Main/Mid runs; the other satellites give the calendar
# and Excel export a realistic four-location schedule board to work with.
DEMO_SUNDAY_RUNS = [
<<<<<<< HEAD
    (8, "Sunday Service", "Main slot", "COG Dasma", "2025-1-00002", "2025-1-00003", "2025-1-00004"),
    (10, "Sunday Service", "Mid slot", "COG Dasma", "2025-1-00006", "2025-1-00007", "2025-1-00008"),
    (8, "Sunday Service", "Main slot", "COG Silang", "2025-1-00009", "2025-1-00010", "2025-1-00011"),
    (9, "Sunday Service", "Main slot", "COG Trece", "2025-1-00005", "2025-1-00006", "2025-1-00007"),
    (10, "Sunday Service", "Sunday slot", "COG Jabez", "2025-1-00008", "2025-1-00009", "2025-1-00012"),
=======
    (8, "Sunday Service", "Main slot", "COG Dasma", "2025-2-0001", "2025-3-0001", "2025-4-0001"),
    (10, "Sunday Service", "Mid slot", "COG Dasma", "2025-2-0002", "2025-3-0002", "2025-4-0002"),
    (8, "Sunday Service", "Main slot", "COG Silang", "2025-1-0003", "2025-2-0003", "2025-3-0003"),
    (9, "Sunday Service", "Main slot", "COG Trece", "2025-1-0002", "2025-2-0002", "2025-3-0002"),
    (10, "Sunday Service", "Sunday slot", "COG Jabez", "2025-4-0002", "2025-1-0003", "2025-4-0003"),
>>>>>>> 79c07b13a72a4b3e5c0b02c2b24c74dbcb397461
]

# (priority, title, location, description, reporter)
DEMO_INCIDENTS = [
    (PRIORITY_CRITICAL, "Main dimmer rack tripped", "COG Dasma",
     "Par cans on channel 12-16 went dark mid-worship. Rack reset brought them back "
     "but channel 14 keeps dropping.", "2025-2-0001"),
    (PRIORITY_HIGH, "Only one working gooseneck", "COG Silang",
     "The second pulpit light is dead. We borrowed one from storage but it is not "
     "mounted properly.", "2025-2-0002"),
    (PRIORITY_MEDIUM, "XLR cable intermittent", "COG Dasma",
     "Channel 3 on the snake cuts out when the cable is moved near the stage lip.",
     "2025-3-0001"),
    (PRIORITY_LOW, "Spare gel sheets running low", "COG Dasma",
     "Down to two sheets of CTB. Still enough for this month.", "2025-4-0001"),
]


def _count(pk_column):
    return db.session.scalar(db.select(db.func.count(pk_column))) or 0


def _schedule_events_in_month(schedule_month):
    """Count existing slots so debug data never duplicates a chosen month."""
    if schedule_month.month == 12:
        next_month = date(schedule_month.year + 1, 1, 1)
    else:
        next_month = date(schedule_month.year, schedule_month.month + 1, 1)
    return db.session.scalar(
        db.select(db.func.count(ScheduleEvent.event_id)).where(
            ScheduleEvent.starts_at >= datetime.combine(schedule_month, time.min),
            ScheduleEvent.starts_at < datetime.combine(next_month, time.min),
        )
    ) or 0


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
    admin = users["2025-1-0001"]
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


def _sundays_in_month(schedule_month):
    """Return every Sunday in a requested demo calendar month."""
    _, days_in_month = monthrange(schedule_month.year, schedule_month.month)
    return [
        date(schedule_month.year, schedule_month.month, day)
        for day in range(1, days_in_month + 1)
        if date(schedule_month.year, schedule_month.month, day).weekday() == 6
    ]


def _create_events(users, now, schedule_month):
    """Seed a full lighting calendar into the administrator's chosen month."""
    sundays = _sundays_in_month(schedule_month)
    # Keep a useful mix of published and draft cards regardless of the month
    # chosen for debugging: the last two Sundays remain work-in-progress.
    published_weeks = max(1, len(sundays) - 2)
    created = 0

    for week_index, service_day in enumerate(sundays):
        published = week_index < published_weeks
        for run_index, run in enumerate(DEMO_SUNDAY_RUNS):
            hour, title, slot_name, venue, ld, assist, observer = run
            start = datetime.combine(service_day, time(hour=hour))
            event = ScheduleEvent(
                title=title,
                slot_name=slot_name,
                starts_at=start,
                venue=venue,
                notes="",
<<<<<<< HEAD
                created_by_id=users["2025-2-00001"].id,
=======
                created_by_id=users["2025-1-0001"].id,
>>>>>>> 79c07b13a72a4b3e5c0b02c2b24c74dbcb397461
                created_at=now,
            )
            db.session.add(event)
            db.session.flush()

            if published:
                event.published_at = now - timedelta(days=1)

            status = STATUS_PENDING if published else STATUS_DRAFT
            assignments = []
            for role, member_id in (
                (ROLE_LD, ld),
                (ROLE_ASSIST, assist),
                (ROLE_OBSERVER, observer),
            ):
                assignment = ScheduleAssignment(
                    event_id=event.event_id,
                    user_id=users[member_id].id,
                    role=role,
                    status=status,
                )
                assignments.append(assignment)
                db.session.add(assignment)

            # Keep a small spread of answers for the My Schedule debug view.
            if published and run_index == 0:
                assignments[0].status = STATUS_CONFIRMED
                assignments[1].status = STATUS_DECLINED
                assignments[1].reason = "Was out of town; admin swapped me out."
                assignments[0].responded_at = now - timedelta(days=8)
                assignments[1].responded_at = now - timedelta(days=8)
            elif published and run_index == 1:
                assignments[0].status = STATUS_CONFIRMED
                assignments[0].responded_at = now - timedelta(hours=6)

            for assignment in assignments:
                if assignment.status == STATUS_PENDING:
                    notify(
                        assignment.user_id,
                        f"You are scheduled as {assignment.role} for {event.schedule_label} on "
                        f"{start:%b %d, %Y}. Please confirm.",
                        f"/my-schedule?date={start.date().isoformat()}",
                    )
            created += 1

    return created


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
    admin = users["2025-1-0001"]
    entries = (
        (14, "published", "Sunday First Service (3 crew asked to confirm)", "/admin/schedule"),
        (52, "swapped", "Light Assist on Sunday Service (COG Silang): Noel Reyes → Joy Villanueva", "/admin/schedule"),
        (140, "resolved", 'Incident "Only one working gooseneck" (High, COG Silang)', "/admin/incidents"),
        (320, "added a member", "Mark Aquino (2025-4-0004) · COG Trece", "/members"),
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
    help="Add missing demo rows even if the database already has data.",
)
@click.option(
    "--schedule-month",
    type=CALENDAR_MONTH,
    metavar="YYYY-MM",
    help="Calendar month for demo service slots; omit to choose it interactively.",
)
@with_appcontext
def seed_demo_command(force, schedule_month):
    """Fill the database with sample crew, attendance, checklist, gear, schedule, and incidents."""
    has_users = _count(User.id)
    has_equipment = _count(Equipment.equipment_id)

    if (has_users or has_equipment) and not force:
        raise click.ClickException(
            "This database already has data. Re-run with --force to top up "
            "the missing demo tables, or use a fresh database."
        )

    if schedule_month is None:
        default_month = today_pht().replace(day=1)
        schedule_month = click.prompt(
            "Calendar month for demo schedules (YYYY-MM)",
            default=default_month.strftime("%Y-%m"),
            show_default=True,
            type=CALENDAR_MONTH,
        )

    now = utcnow()
    users = _create_users()

    if _count(Attendance.attendance_id) == 0:
        _create_attendance(users, now)

    if _count(ChecklistItem.checklist_item_id) == 0:
        _create_checklist(users, now)

    if _count(Equipment.equipment_id) == 0:
        _create_equipment()

    schedule_count = _schedule_events_in_month(schedule_month)
    created_schedule_count = 0
    if schedule_count == 0:
        created_schedule_count = _create_events(users, now, schedule_month)

    if _count(IncidentReport.report_id) == 0:
        _create_incidents(users, now)

    if _count(ActivityLog.log_id) == 0:
        _create_activity(users, now)

    db.session.commit()

    schedule_label = schedule_month.strftime("%B %Y")
    if created_schedule_count:
        click.echo(
            f"Added {created_schedule_count} demo service slot(s) to {schedule_label}."
        )
    else:
        click.echo(
            f"Kept the existing {schedule_count} service slot(s) in {schedule_label}."
        )
    click.echo(
        f"Open /admin/schedule?year={schedule_month.year}&month={schedule_month.month} "
        "to review the calendar."
    )
    click.echo(f"Demo data ready. Sign in with {DEMO_USERS[0][0]} / {DEMO_PASSWORD}")


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------


def _prompt_account_password():
    """Use the shared temporary password on Enter; confirm only custom input."""
    prompt = (
        "Password (at least 8 characters; press Enter for "
        f"{DEFAULT_MEMBER_PASSWORD})"
    )

    while True:
        password = click.prompt(prompt, default="", show_default=False)
        if password == "":
            return DEFAULT_MEMBER_PASSWORD, True

        if len(password) < 8:
            click.echo("Password must be at least 8 characters. Try again.", err=True)
            continue

        confirmation = click.prompt("Repeat for confirmation")
        if password == confirmation:
            return password, False

        click.echo("Passwords do not match. Try again.", err=True)


def _account_password(password):
    """Resolve an option value or an interactive password/default choice."""
    if password is None:
        return _prompt_account_password()
    return (password or DEFAULT_MEMBER_PASSWORD), not bool(password)


def _create_account(
<<<<<<< HEAD
    graduation_year, firstname, lastname, email, password, is_admin, must_change=True
=======
    graduation_year, firstname, lastname, email, password, location, is_admin,
    must_change=True,
>>>>>>> 79c07b13a72a4b3e5c0b02c2b24c74dbcb397461
):
    """Insert one account, raising ClickException on bad or duplicate input."""
    firstname = firstname.strip()
    lastname = lastname.strip()
    email = email.strip().lower()
    location = location.strip()

    if not all((firstname, lastname, email, location)):
        raise click.ClickException("Names, email, and satellite are all required.")
    if len(password) < 8:
        raise click.ClickException("Password must be at least 8 characters.")

    existing = db.session.scalar(db.select(User).where(User.email == email))
    if existing:
        raise click.ClickException(f"'{email}' is already in use by another account.")

    try:
        member_id = allocate_member_id(graduation_year, location)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    user = User(
        member_id=member_id,
        firstname=firstname,
        lastname=lastname,
        email=email,
        password_hash=generate_password_hash(password),
        is_admin=is_admin,
        location=location,
        must_change_password=must_change,
    )
    db.session.add(user)
    db.session.commit()

    role = "Administrator" if is_admin else "Member"
    click.echo()
    click.echo(f"{role} account created")
    click.echo(f"  Member ID: {user.member_id}")
    click.echo(f"  Name:      {user.full_name}")
<<<<<<< HEAD
=======
    click.echo(f"  Satellite: {user.location}")
>>>>>>> 79c07b13a72a4b3e5c0b02c2b24c74dbcb397461
    click.echo(f"  Password:  {password}")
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
    "--location",
    type=click.Choice(LOCATIONS, case_sensitive=False),
    help="Satellite used for the middle member-ID code.",
)
@click.option(
    "--password",
    help=(
        "Password (8+ characters). Omit it to choose one interactively; pass an "
        f"empty value to use {DEFAULT_MEMBER_PASSWORD}."
    ),
)
@click.option("--admin", is_flag=True, help="Make this account an administrator.")
@click.option(
    "--no-force-change",
    is_flag=True,
    help="Keep the password as given; do not ask for a new one on first sign-in.",
)
@with_appcontext
def create_user_command(
    graduation_year, first_name, last_name, email, location, password, admin,
    no_force_change,
):
    """Create a single account and issue its next permanent member ID.

    Prompts for anything you leave out, so it works interactively or scripted:

        flask --app run.py create-user --admin

        flask --app run.py create-user --graduation-year 2025 --first-name Noel --last-name Reyes --email noel@example.com --location "COG Silang"

<<<<<<< HEAD
    The final ID is assigned automatically. Press Enter at the password prompt
    to use the temporary default, or type a custom password and confirm it. The
    member then chooses their own password unless you pass --no-force-change.
=======
    The final ID is assigned from the graduation year, satellite, and that
    satellite's next sequence. Press Enter at the password prompt to use the
    temporary default, or type a custom password and confirm it. The member
    then chooses their own password unless you pass --no-force-change.
>>>>>>> 79c07b13a72a4b3e5c0b02c2b24c74dbcb397461
    """
    year_type = click.IntRange(MIN_GRADUATION_YEAR, MAX_GRADUATION_YEAR)
    location_type = click.Choice(LOCATIONS, case_sensitive=False)
    graduation_year = graduation_year or click.prompt("Graduation year", type=year_type)
    first_name = first_name or click.prompt("First name")
    last_name = last_name or click.prompt("Last name")
    email = email or click.prompt("Email")
<<<<<<< HEAD
=======
    location = location or click.prompt(
        "Satellite",
        type=location_type,
        default=LOCATIONS[0],
        show_default=True,
    )
>>>>>>> 79c07b13a72a4b3e5c0b02c2b24c74dbcb397461
    password, _ = _account_password(password)

    _create_account(
        graduation_year, first_name, last_name, email, password, location, admin,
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
<<<<<<< HEAD
    password, used_default_password = _prompt_account_password()

    _create_account(
        graduation_year, first_name, last_name, email, password, True,
=======
    location = click.prompt(
        "Satellite",
        type=click.Choice(LOCATIONS, case_sensitive=False),
        default=LOCATIONS[0],
        show_default=True,
    )
    password, used_default_password = _prompt_account_password()

    _create_account(
        graduation_year, first_name, last_name, email, password, location, True,
>>>>>>> 79c07b13a72a4b3e5c0b02c2b24c74dbcb397461
        # A deliberate custom bootstrap password keeps the legacy behaviour;
        # the shared default is temporary and must be changed after sign-in.
        must_change=used_default_password,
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
