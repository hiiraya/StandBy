from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Attendance, ChecklistItem, Equipment, User

main_bp = Blueprint("main", __name__)

# Shown on the overview welcome banner.
VERSE = {
    "text": "And God said, Let there be light: and there was light.",
    "reference": "Genesis 1:3",
}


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


@main_bp.route("/index")
@login_required
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.overview"))
    return redirect(url_for("login.index"))


@main_bp.route("/overview")
@login_required
def overview():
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

    return render_template(
        "overview.html",
        checked_in=checked_in,
        crew_total=crew_total,
        tasks_done=tasks_done,
        tasks_total=tasks_total,
        gear_out=gear_out,
        gear_total=gear_total,
        gear_issues=gear_issues,
        verse=VERSE,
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
