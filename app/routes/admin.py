from datetime import date
import click
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import or_
from werkzeug.security import generate_password_hash

from app.auth import admin_required
from app.extensions import db
from app.forms import ScheduleEventForm, UserForm
from app.models import IncidentReport, ScheduleAssignment, ScheduleEvent, User
from app.models.incident import PRIORITIES
from app.models.schedule import ROLE_ASSIST, ROLE_LD
from app.utils import utcnow
from app.services import (
    checklist_status as get_checklist_status,
    latest_report_by_location,
    recent_reports,
)


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/users/new", methods=["GET", "POST"])
@admin_required
def create_user():
    form = UserForm()
    if form.validate_on_submit():
        member_id = form.member_id.data.strip()
        email = form.email.data.strip().lower()
        existing_user = db.session.scalar(
            db.select(User).where(
                or_(User.member_id == member_id, User.email == email)
            )
        )
        if existing_user:
            flash("That member ID or email is already in use.", "error")
        else:
            user = User(
                member_id=member_id,
                firstname=form.firstname.data.strip(),
                lastname=form.lastname.data.strip(),
                email=email,
                password_hash=generate_password_hash(form.password.data),
                is_admin=form.is_admin.data,
            )
            db.session.add(user)
            db.session.commit()
            flash("Account created.", "success")
            return redirect(url_for("main.index"))

    return render_template("admin/create_user.html", form=form)


@admin_bp.route("/schedule", methods=["GET", "POST"])
@admin_required
def schedule():
    """Admin: create an event and slot members into LD / Light Assist."""
    users = db.session.scalars(
        db.select(User).order_by(User.firstname, User.lastname)
    ).all()

    form = ScheduleEventForm()
    form.set_crew_choices(users)

    if form.validate_on_submit():
        director = db.session.get(User, form.light_director_id.data)
        assist_id = form.light_assist_id.data or 0
        assist = db.session.get(User, assist_id) if assist_id else None

        if director is None:
            flash("Pick a light director.", "error")
        elif assist is not None and assist.id == director.id:
            flash("The light director and light assist must be different people.", "error")
        else:
            event = ScheduleEvent(
                title=form.title.data.strip(),
                starts_at=form.starts_at.data,
                venue=form.venue.data,
                notes=(form.notes.data or "").strip(),
                created_by_id=current_user.id,
                created_at=utcnow(),
            )
            db.session.add(event)
            db.session.flush()

            db.session.add(
                ScheduleAssignment(
                    event_id=event.event_id,
                    user_id=director.id,
                    role=ROLE_LD,
                )
            )
            if assist is not None:
                db.session.add(
                    ScheduleAssignment(
                        event_id=event.event_id,
                        user_id=assist.id,
                        role=ROLE_ASSIST,
                    )
                )
            db.session.commit()
            flash(f"{event.title} added to the schedule.", "success")
            return redirect(url_for("admin.schedule"))

    events = db.session.scalars(
        db.select(ScheduleEvent).order_by(ScheduleEvent.starts_at.desc()).limit(20)
    ).all()

    return render_template(
        "admin/schedule.html",
        form=form,
        events=events,
        now=utcnow(),
    )


@admin_bp.route("/schedule/<int:event_id>/delete", methods=["POST"])
@admin_required
def delete_event(event_id):
    event = db.session.get(ScheduleEvent, event_id)
    if event is None:
        abort(404)
    title = event.title
    db.session.delete(event)
    db.session.commit()
    flash(f"{title} removed from the schedule.", "success")
    return redirect(url_for("admin.schedule"))


@admin_bp.route("/incidents")
@admin_required
def incidents():
    """Admin: triage member incident reports, most urgent first."""
    priority = request.args.get("priority", "").strip()
    show_resolved = request.args.get("resolved") == "1"

    statement = db.select(IncidentReport)
    if priority in PRIORITIES:
        statement = statement.where(IncidentReport.priority == priority)
    if not show_resolved:
        statement = statement.where(IncidentReport.is_resolved.is_(False))

    reports = db.session.scalars(
        statement.order_by(IncidentReport.created_at.desc())
    ).all()

    # Urgent first, then most recent; resolved sink to the bottom.
    reports = sorted(
        reports,
        key=lambda r: (r.is_resolved, -r.priority_rank, -r.created_at.timestamp()),
    )

    counts = {value: 0 for value in PRIORITIES}
    for row in db.session.scalars(db.select(IncidentReport)).all():
        if row.priority in counts:
            counts[row.priority] += 1

    return render_template(
        "admin/incidents.html",
        reports=reports,
        counts=counts,
        priorities=PRIORITIES,
        active_priority=priority,
        show_resolved=show_resolved,
        open_count=sum(
            1
            for row in db.session.scalars(db.select(IncidentReport)).all()
            if not row.is_resolved
        ),
    )


@admin_bp.route("/incidents/<int:report_id>/resolve", methods=["POST"])
@admin_required
def resolve_incident(report_id):
    report = db.session.get(IncidentReport, report_id)
    if report is None:
        abort(404)

    report.is_resolved = not report.is_resolved
    report.resolved_at = utcnow() if report.is_resolved else None
    report.resolved_by_id = current_user.id if report.is_resolved else None
    db.session.commit()
    flash(
        f"Report marked {'resolved' if report.is_resolved else 'open'}.",
        "success",
    )
    return redirect(request.referrer or url_for("admin.incidents"))


@admin_bp.route("/checklist-status")
@admin_required
def checklist_status():
    """Which locations have not submitted a checklist for the selected day."""
    raw_day = request.args.get("date", "").strip()
    day = date.today()
    if raw_day:
        try:
            day = date.fromisoformat(raw_day)
        except ValueError:
            flash("That date could not be read, showing today instead.", "error")

    status = get_checklist_status(day)

    return render_template(
        "admin/checklist_status.html",
        day=day,
        rows=status["rows"],
        pending=status["pending"],
        submitted=status["submitted"],
        total=status["total"],
        latest=latest_report_by_location(),
        recent=recent_reports(limit=10),
        today=date.today(),
    )


@click.command("create-admin")
def create_admin_command():
    """Create an administrator from the command line for initial setup."""
    from flask import current_app

    with current_app.app_context():
        member_id = click.prompt("Member ID").strip()
        firstname = click.prompt("First name").strip()
        lastname = click.prompt("Last name").strip()
        email = click.prompt("Email").strip().lower()
        password = click.prompt(
            "Password (at least 8 characters)", confirmation_prompt=True
        )

        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")

        existing_user = db.session.scalar(
            db.select(User).where(
                or_(User.member_id == member_id, User.email == email)
            )
        )
        if existing_user:
            raise click.ClickException("That member ID or email is already in use.")

        user = User(
            member_id=member_id,
            firstname=firstname,
            lastname=lastname,
            email=email,
            password_hash=generate_password_hash(password),
            is_admin=True,
        )
        db.session.add(user)
        db.session.commit()
        click.echo(f"Administrator account {member_id} created.")
