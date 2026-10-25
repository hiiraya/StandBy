from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Attendance, ChecklistItem, Equipment, ScheduleCue, User
from app.utils import utcnow

main_bp = Blueprint("main", __name__)


def _scalar(statement, default=0):
    """Run a single-value query and fall back to a default for NULL results."""
    value = db.session.scalar(statement)
    return default if value is None else value


def _equipment_status():
    """Equipment status as a lowercase string, for case-insensitive matching."""
    return db.func.lower(db.func.coalesce(Equipment.status, ""))


def _gear_totals():
    status = _equipment_status()

    total = _scalar(db.select(db.func.coalesce(db.func.sum(Equipment.quantity), 0)))
    checked_out = _scalar(
        db.select(db.func.coalesce(db.func.sum(Equipment.quantity), 0)).where(
            status == Equipment.CHECKED_OUT.lower()
        )
    )
    flagged = _scalar(
        db.select(db.func.count(Equipment.equipment_id)).where(
            status.in_([value.lower() for value in Equipment.ISSUE_STATUSES])
        )
    )
    return checked_out, total, flagged


def _next_cue(now):
    """Return the soonest upcoming cue as (countdown label, title)."""
    cue = db.session.scalar(
        db.select(ScheduleCue)
        .where(ScheduleCue.starts_at >= now)
        .order_by(ScheduleCue.starts_at)
        .limit(1)
    )
    if cue is None:
        return "--:--", "No cue scheduled"

    return _countdown(cue.starts_at - now), cue.title


def _countdown(delta):
    """Format a timedelta as a T-minus label, e.g. ``T-14:00`` or ``T-1d 02:30``."""
    minutes = max(int(delta.total_seconds() // 60), 0)
    days, remainder = divmod(minutes, 24 * 60)
    hours, minutes = divmod(remainder, 60)
    if days:
        return f"T-{days}d {hours:02d}:{minutes:02d}"
    return f"T-{hours:02d}:{minutes:02d}"


@main_bp.route("/index")
@login_required
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.overview"))
    return redirect(url_for("login.index"))


@main_bp.route("/overview")
@login_required
def overview():
    now = utcnow()

    crew_total = _scalar(db.select(db.func.count(User.id)))
    checked_in = _scalar(
        db.select(db.func.count(db.distinct(Attendance.user_id))).where(
            Attendance.checked_out_at.is_(None)
        )
    )

    tasks_total = _scalar(db.select(db.func.count(ChecklistItem.checklist_item_id)))
    tasks_done = _scalar(
        db.select(db.func.count(ChecklistItem.checklist_item_id)).where(
            ChecklistItem.is_done.is_(True)
        )
    )

    gear_out, gear_total, gear_issues = _gear_totals()
    next_time, next_cue = _next_cue(now)

    return render_template(
        "overview.html",
        checked_in=checked_in,
        crew_total=crew_total,
        tasks_done=tasks_done,
        tasks_total=tasks_total,
        gear_out=gear_out,
        gear_total=gear_total,
        gear_issues=gear_issues,
        next_time=next_time,
        next_cue=next_cue,
    )


@main_bp.route("/members")
@login_required
def members():
    return render_template("members.html")


@main_bp.route("/inventory")
@login_required
def inventory():
    items = db.session.scalars(db.select(Equipment).order_by(Equipment.name)).all()
    return render_template("inventory.html", items=items)


@main_bp.route("/schedule")
@login_required
def schedule():
    return render_template("schedule.html")


@main_bp.route("/attendance")
@login_required
def attendance():
    return render_template("attendance.html")


@main_bp.route("/checklist")
@login_required
def checklist():
    return render_template("checklist.html")
