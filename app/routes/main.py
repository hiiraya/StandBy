from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Equipment

main_bp = Blueprint("main", __name__)


@main_bp.route("/index")
@login_required
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.overview"))
    return redirect(url_for("login.index"))


@main_bp.route("/overview")
@login_required
def overview():
    return render_template(
        'overview.html',
        checked_in=48, crew_total=52,
        tasks_done=18, tasks_total=24,
        gear_out=142, gear_total=150, gear_issues=1,
        next_time="T-14:00", next_cue="Cue 04: Opening Moonlight",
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
