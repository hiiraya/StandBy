from calendar import monthrange
from datetime import date, datetime, time

from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import or_
from werkzeug.security import generate_password_hash

from app.auth import admin_required
from app.constants import DEFAULT_MEMBER_PASSWORD
from app.extensions import db
from app.forms import ScheduleEventForm, UserForm
from app.models import (
    IncidentReport,
    log_activity,
    ScheduleAssignment,
    ScheduleEvent,
    User,
    notify,
)
from app.models.incident import PRIORITIES
from app.models.schedule import (
    ROLE_ABBR,
    ROLE_ASSIST,
    ROLE_LD,
    ROLE_OBSERVER,
    ROLES,
    STATUS_DRAFT,
    STATUS_PENDING,
)
from app.utils import today_pht, utcnow
from app.services import (
    checklist_status as get_checklist_status,
    latest_report_by_location,
    recent_reports,
)


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/users/new", methods=["GET", "POST"])
@admin_required
def create_user():
    """Create an account with a temporary password the member must replace."""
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
                password_hash=generate_password_hash(DEFAULT_MEMBER_PASSWORD),
                is_admin=form.is_admin.data,
                location=form.location.data,
                must_change_password=True,
            )
            db.session.add(user)
            db.session.flush()
            log_activity(
                current_user,
                "added a member",
                f"{user.full_name} ({user.member_id}) · {user.location}",
                url_for("main.members"),
            )
            db.session.commit()
            flash(
                f"{user.full_name} was added. They sign in with "
                f"{DEFAULT_MEMBER_PASSWORD} and pick their own password straight away.",
                "success",
            )
            return redirect(url_for("main.members"))

    return render_template("admin/create_user.html", form=form)


# ---------------------------------------------------------------------------
# Schedule calendar
# ---------------------------------------------------------------------------

MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def _month_bounds(year, month):
    """First and last calendar date of the month."""
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def _shift_month(year, month, delta):
    index = (year * 12 + (month - 1)) + delta
    return index // 12, index % 12 + 1


def _assignments_for(event, form, users_by_id):
    """Validate the three role picks and return (assignments, error)."""
    picks = [
        (ROLE_LD, form.light_director_id.data, "light director"),
        (ROLE_ASSIST, form.light_assist_id.data, "light assist"),
        (ROLE_OBSERVER, form.observer_id.data, "observer"),
    ]

    chosen = []
    for role, user_id, label in picks:
        if not user_id:
            if role == ROLE_LD:
                return None, "Pick a light director."
            continue
        user = users_by_id.get(user_id)
        if user is None:
            return None, f"That {label} could not be found."
        chosen.append((role, user))

    ids = [user.id for _, user in chosen]
    if len(ids) != len(set(ids)):
        return None, "Each person can only hold one role on a day."

    return chosen, None


def _wants_fragments():
    """True when the request came from the calendar's fetch-based UI."""
    return request.headers.get("X-StandBy-Ajax") == "1"


def _build_schedule_context(year, month, selected, prefill=True, submitted=None):
    """Everything the calendar fragments need for one month and optional day.

    ``submitted`` keeps a rejected form's values on screen instead of throwing
    the admin's typing away when validation fails.
    """
    today = today_pht()
    first, last = _month_bounds(year, month)

    events = db.session.scalars(
        db.select(ScheduleEvent)
        .where(db.func.date(ScheduleEvent.starts_at) >= first)
        .where(db.func.date(ScheduleEvent.starts_at) <= last)
        .order_by(ScheduleEvent.starts_at)
    ).all()

    events_by_day = {}
    for event in events:
        events_by_day.setdefault(event.starts_at.day, []).append(event)

    weeks = []
    week = [None] * first.weekday()
    for day in range(1, last.day + 1):
        week.append(day)
        if len(week) == 7:
            weeks.append(week)
            week = []
    if week:
        weeks.append(week + [None] * (7 - len(week)))

    users = db.session.scalars(
        db.select(User).order_by(User.firstname, User.lastname)
    ).all()

    form = ScheduleEventForm()
    form.set_crew_choices(users)

    selected_event = None
    if selected is not None:
        selected_event = db.session.scalar(
            db.select(ScheduleEvent)
            .where(db.func.date(ScheduleEvent.starts_at) == selected)
            .order_by(ScheduleEvent.event_id)
        )
        if prefill:
            form.day.data = selected.isoformat()
            form.starts_at.data = (
                selected_event.starts_at if selected_event
                else datetime.combine(selected, time(hour=8))
            )
            form.venue.data = selected_event.venue if selected_event else form.venue.data
            form.title.data = (
                selected_event.title if selected_event else form.title.data or "Sunday Service"
            )
            form.notes.data = selected_event.notes if selected_event else ""
            for role, field in (
                (ROLE_LD, form.light_director_id),
                (ROLE_ASSIST, form.light_assist_id),
                (ROLE_OBSERVER, form.observer_id),
            ):
                person = selected_event.person_for_role(role) if selected_event else None
                field.data = person.id if person else 0

    if submitted is not None:
        for name in (
            "day",
            "title",
            "starts_at",
            "venue",
            "notes",
            "light_director_id",
            "light_assist_id",
            "observer_id",
        ):
            field = getattr(form, name, None)
            source = getattr(submitted, name, None)
            if field is not None and source is not None:
                field.data = source.data

    drafts = db.session.scalar(
        db.select(db.func.count(ScheduleEvent.event_id)).where(
            ScheduleEvent.published_at.is_(None)
        )
    )

    return {
        "form": form,
        "year": year,
        "month": month,
        "month_name": MONTH_NAMES[month - 1],
        "weeks": weeks,
        "events_by_day": events_by_day,
        "today": today,
        "selected": selected,
        "selected_event": selected_event,
        "users": users,
        "roles": (ROLE_LD, ROLE_ASSIST, ROLE_OBSERVER),
        "role_abbr": ROLE_ABBR,
        "prev_month": _shift_month(year, month, -1),
        "next_month": _shift_month(year, month, 1),
        "draft_count": drafts or 0,
        "now": utcnow(),
    }


def _fragments(context):
    return {
        "calendar_html": render_template("admin/partials/calendar.html", **context),
        "editor_html": render_template("admin/partials/day_editor.html", **context),
        "actions_html": render_template("admin/partials/publish_all.html", **context),
        "selected": context["selected"].isoformat() if context["selected"] else None,
    }


def _schedule_reply(message, category, year, month, selected, submitted=None):
    """JSON fragments for the fetch UI, or a normal redirect without JS."""
    if _wants_fragments():
        context = _build_schedule_context(year, month, selected, submitted=submitted)
        payload = {
            "ok": category != "error",
            "message": message,
            "category": category,
        }
        payload.update(_fragments(context))
        return jsonify(payload)

    flash(message, category)
    if selected is not None:
        return redirect(url_for("admin.schedule", date=selected.isoformat()))
    return redirect(url_for("admin.schedule", year=year, month=month))


@admin_bp.route("/schedule")
@admin_required
def schedule():
    """Month calendar; clicking a day opens that day's editor in place."""
    today = today_pht()

    selected_raw = request.args.get("date", "").strip()
    selected = None
    if selected_raw:
        try:
            selected = date.fromisoformat(selected_raw)
        except ValueError:
            flash("That date could not be read.", "error")

    anchor = selected or today
    try:
        year = int(request.args.get("year", anchor.year))
        month = int(request.args.get("month", anchor.month))
        if not 1 <= month <= 12 or not 2000 <= year <= 2100:
            raise ValueError
    except (TypeError, ValueError):
        year, month = anchor.year, anchor.month

    context = _build_schedule_context(year, month, selected)
    return render_template("admin/schedule.html", **context)


@admin_bp.route("/schedule/day/<iso_day>")
@admin_required
def schedule_day(iso_day):
    """Calendar fragments for one day, fetched when a cell is clicked."""
    try:
        day = date.fromisoformat(iso_day)
    except ValueError:
        return jsonify({"ok": False, "message": "That date could not be read."}), 400

    try:
        year = int(request.args.get("year", day.year))
        month = int(request.args.get("month", day.month))
    except (TypeError, ValueError):
        year, month = day.year, day.month

    context = _build_schedule_context(year, month, day)
    payload = {"ok": True}
    payload.update(_fragments(context))
    return jsonify(payload)


@admin_bp.route("/schedule/save", methods=["POST"])
@admin_required
def save_schedule_day():
    """Create or update the assignments for one calendar day."""
    users = db.session.scalars(db.select(User)).all()
    users_by_id = {user.id: user for user in users}

    form = ScheduleEventForm()
    form.set_crew_choices(users)

    try:
        day = date.fromisoformat((form.day.data or "").strip()) if form.day.data else None
    except ValueError:
        day = None

    if not form.validate_on_submit():
        messages = " ".join(err for errs in form.errors.values() for err in errs)
        if _wants_fragments():
            context = _build_schedule_context(
                (day or today_pht()).year,
                (day or today_pht()).month,
                day,
                submitted=form,
            )
            payload = {
                "ok": False,
                "message": messages or "That schedule could not be saved.",
                "category": "error",
                "errors": {field: errs for field, errs in form.errors.items()},
            }
            payload.update(_fragments(context))
            return jsonify(payload), 422
        flash(messages or "That schedule could not be saved.", "error")
        return redirect(url_for("admin.schedule"))

    if day is None:
        return _schedule_reply(
            "Pick a day from the calendar first.",
            "error",
            today_pht().year,
            today_pht().month,
            None,
        )

    chosen, error = _assignments_for(form, form, users_by_id)
    if error:
        return _schedule_reply(
            error, "error", day.year, day.month, day, submitted=form
        )

    event = db.session.scalar(
        db.select(ScheduleEvent)
        .where(db.func.date(ScheduleEvent.starts_at) == day)
        .order_by(ScheduleEvent.event_id)
    )
    starts_at = form.starts_at.data or datetime.combine(day, time(hour=8))

    if event is None:
        event = ScheduleEvent(created_by_id=current_user.id, created_at=utcnow())
        db.session.add(event)

    was_published = event.is_published
    event.title = form.title.data.strip()
    event.starts_at = starts_at
    event.venue = form.venue.data
    event.notes = (form.notes.data or "").strip()

    existing = {assignment.role: assignment for assignment in event.assignments}
    keep_user_ids = set()

    for role, user in chosen:
        keep_user_ids.add(user.id)
        current = existing.get(role)
        if current is not None and current.user_id == user.id:
            continue
        if current is not None:
            db.session.delete(current)
        db.session.add(
            ScheduleAssignment(
                event=event,
                user_id=user.id,
                role=role,
                status=STATUS_PENDING if was_published else STATUS_DRAFT,
                responded_at=None,
            )
        )

    for role, current in existing.items():
        if current.user_id not in keep_user_ids:
            db.session.delete(current)

    db.session.flush()

    if was_published:
        for role, user in chosen:
            assignment = event.assignment_for_role(role)
            if assignment is not None and assignment.status == STATUS_PENDING:
                notify(
                    user.id,
                    f"You have been assigned as {role} for {event.title} on "
                    f"{day:%b %d, %Y}. Please confirm.",
                    url_for("main.my_schedule"),
                )

    db.session.commit()

    message = f"Saved {event.title} on {day:%b %d, %Y}."
    if not was_published:
        message += " Publish it when you are ready for members to confirm."
    return _schedule_reply(message, "success", day.year, day.month, day)


@admin_bp.route("/schedule/<int:event_id>/publish", methods=["POST"])
@admin_required
def publish_event(event_id):
    """Make a day visible to members and ask each of them to confirm."""
    event = db.session.get(ScheduleEvent, event_id)
    if event is None:
        abort(404)

    day = event.event_date
    if event.is_published:
        return _schedule_reply(
            "That day is already published.", "warning", day.year, day.month, day
        )

    event.published_at = utcnow()
    for assignment in event.assignments:
        assignment.status = STATUS_PENDING
        assignment.responded_at = None
        notify(
            assignment.user_id,
            f"You are scheduled as {assignment.role} for {event.title} on "
            f"{event.starts_at:%b %d, %Y}. Please confirm.",
            url_for("main.my_schedule"),
        )

    log_activity(
        current_user,
        "published",
        f"{event.title} on {day:%b %d} ({len(event.assignments)} crew asked to confirm)",
        url_for("admin.schedule", date=day.isoformat()),
    )
    db.session.commit()
    return _schedule_reply(
        f"{day:%b %d} published — {len(event.assignments)} member(s) notified.",
        "success",
        day.year,
        day.month,
        day,
    )


@admin_bp.route("/schedule/<int:event_id>/swap/<role>", methods=["POST"])
@admin_required
def swap_assignment(event_id, role):
    """Swap the member holding one role, e.g. when they decline."""
    event = db.session.get(ScheduleEvent, event_id)
    if event is None:
        abort(404)
    if role not in ROLES:
        abort(404)

    day = event.event_date

    try:
        new_user_id = int(request.form.get("user_id", "0"))
    except ValueError:
        new_user_id = 0

    new_user = db.session.get(User, new_user_id) if new_user_id else None
    if new_user is None:
        return _schedule_reply(
            "Pick a member to swap in.", "error", day.year, day.month, day
        )

    current = event.assignment_for_role(role)
    if current is not None and current.user_id == new_user.id:
        return _schedule_reply(
            f"{new_user.firstname} already holds {role}.", "warning", day.year, day.month, day
        )

    taken = {
        assignment.user_id
        for assignment in event.assignments
        if assignment.assignment_id != (current.assignment_id if current else None)
    }
    if new_user.id in taken:
        return _schedule_reply(
            "That member already holds another role on this day.",
            "error",
            day.year,
            day.month,
            day,
        )

    previous = current.user if current is not None else None

    if current is not None:
        db.session.delete(current)

    db.session.add(
        ScheduleAssignment(
            event_id=event.event_id,
            user_id=new_user.id,
            role=role,
            status=STATUS_PENDING if event.is_published else STATUS_DRAFT,
        )
    )

    if event.is_published:
        notify(
            new_user.id,
            f"You have been swapped in as {role} for {event.title} on "
            f"{event.starts_at:%b %d, %Y}. Please confirm.",
            url_for("main.my_schedule"),
        )
        if previous is not None:
            notify(
                previous.id,
                f"You have been swapped out of {role} for {event.title} on "
                f"{event.starts_at:%b %d, %Y}.",
                url_for("main.my_schedule"),
            )

    log_activity(
        current_user,
        "swapped",
        f"{role} on {event.title} ({day:%b %d}): "
        + (f"{previous.full_name} → {new_user.full_name}" if previous else f"added {new_user.full_name}"),
        url_for("admin.schedule", date=day.isoformat()),
    )
    db.session.commit()
    return _schedule_reply(
        f"{role} now assigned to {new_user.firstname} {new_user.lastname}"
        + (" — they have been notified." if event.is_published else " (draft)."),
        "success",
        day.year,
        day.month,
        day,
    )


@admin_bp.route("/schedule/publish-all", methods=["POST"])
@admin_required
def publish_all():
    """Publish every draft day in the visible month."""
    today = today_pht()
    try:
        year = int(request.form.get("year", today.year))
        month = int(request.form.get("month", today.month))
    except (TypeError, ValueError):
        year, month = today.year, today.month

    first, last = _month_bounds(year, month)

    drafts = db.session.scalars(
        db.select(ScheduleEvent)
        .where(db.func.date(ScheduleEvent.starts_at) >= first)
        .where(db.func.date(ScheduleEvent.starts_at) <= last)
        .where(ScheduleEvent.published_at.is_(None))
    ).all()

    notified = 0
    for event in drafts:
        event.published_at = utcnow()
        for assignment in event.assignments:
            assignment.status = STATUS_PENDING
            assignment.responded_at = None
            notify(
                assignment.user_id,
                f"You are scheduled as {assignment.role} for {event.title} on "
                f"{event.starts_at:%b %d, %Y}. Please confirm.",
                url_for("main.my_schedule"),
            )
            notified += 1

    if drafts:
        log_activity(
            current_user,
            "published",
            f"{len(drafts)} day(s) of the {MONTH_NAMES[month - 1]} schedule "
            f"({notified} notification{'s' if notified != 1 else ''})",
            url_for("admin.schedule", year=year, month=month),
        )

    db.session.commit()

    if drafts:
        message = (
            f"Published {len(drafts)} day(s) for {MONTH_NAMES[month - 1]} — "
            f"{notified} member(s) notified."
        )
        category = "success"
    else:
        message = "There were no draft days to publish."
        category = "warning"

    if _wants_fragments():
        context = _build_schedule_context(year, month, None)
        payload = {"ok": category != "error", "message": message, "category": category}
        payload.update(_fragments(context))
        return jsonify(payload)

    flash(message, category)
    return redirect(url_for("admin.schedule", year=year, month=month))


@admin_bp.route("/schedule/<int:event_id>/delete", methods=["POST"])
@admin_required
def delete_event(event_id):
    event = db.session.get(ScheduleEvent, event_id)
    if event is None:
        abort(404)
    day = event.event_date
    title = event.title
    db.session.delete(event)
    log_activity(
        current_user,
        "removed",
        f"{title} on {day:%b %d}",
        url_for("admin.schedule", year=day.year, month=day.month),
    )
    db.session.commit()
    # The day no longer exists, so close the editor rather than showing a
    # blank form for a slot that was just removed.
    return _schedule_reply(
        f"{title} removed from the schedule.", "success", day.year, day.month, None
    )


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
    log_activity(
        current_user,
        "resolved" if report.is_resolved else "reopened",
        f'Incident "{report.title}" ({report.priority}, {report.location})',
        url_for("admin.incidents", status="all"),
    )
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
    day = today_pht()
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
        today=today_pht(),
    )
