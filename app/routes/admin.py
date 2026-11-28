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
    send_file,
    url_for,
)
from flask_login import current_user
from sqlalchemy.orm import selectinload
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
from app.schedule_export import build_schedule_workbook
from app.utils import today_pht, utcnow
from app.services import (
    allocate_member_id,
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
        email = form.email.data.strip().lower()
        existing_user = db.session.scalar(
            db.select(User).where(User.email == email)
        )
        if existing_user:
            flash("That email is already in use.", "error")
        else:
            try:
                member_id = allocate_member_id(
                    form.graduation_year.data,
                    form.location.data,
                )
            except ValueError as exc:
                form.graduation_year.errors.append(str(exc))
            else:
                user = User(
                    member_id=member_id,
                    firstname=form.firstname.data.strip(),
                    lastname=form.lastname.data.strip(),
                    email=email,
                    password_hash=generate_password_hash(DEFAULT_MEMBER_PASSWORD),
                    is_admin=form.is_admin.data,
                    location=form.location.data,
                    birthday=form.birthday.data,
                    phone_number=(form.phone_number.data or "").strip() or None,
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
                    f"{user.full_name} was added as {user.member_id}. They sign in with "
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


def _assignments_for(form, users_by_id):
    """Validate the three role picks and return (assignments, error).

    A person can serve in different service slots on the same day, but cannot
    be assigned to two of the three lighting roles inside one slot.
    """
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
        return None, "Each person can only hold one role in a service slot."

    return chosen, None


def _wants_fragments():
    """True when the request came from the calendar's fetch-based UI."""
    return request.headers.get("X-StandBy-Ajax") == "1"


def _safe_form_prefix(raw_prefix):
    """Only accept the prefixes the editor itself renders.

    Form prefixes give every slot a unique set of ids/names, while this guard
    avoids letting a forged value make WTForms read arbitrary request keys.
    """
    prefix = (raw_prefix or "").strip()
    if prefix == "new-":
        return prefix
    if prefix.startswith("slot-") and prefix.endswith("-"):
        identifier = prefix[len("slot-"):-1]
        if identifier.isdigit():
            return prefix
    return "new-"


def _slot_form(users, selected, event=None, submitted=None):
    """Build one independently addressable service-slot form."""
    prefix = f"slot-{event.event_id}-" if event is not None else "new-"
    if submitted is not None and submitted._prefix == prefix:
        form = submitted
    else:
        form = ScheduleEventForm(prefix=prefix)
        if selected is not None:
            form.day.data = selected.isoformat()
            form.event_id.data = str(event.event_id) if event is not None else ""
            form.title.data = event.title if event is not None else "Sunday Service"
            form.slot_name.data = event.slot_name if event is not None else "Main slot"
            form.starts_at.data = (
                event.starts_at
                if event is not None
                else datetime.combine(selected, time(hour=8))
            )
            form.venue.data = event.venue if event is not None else current_user.location
            form.notes.data = event.notes if event is not None else ""
            for role, field in (
                (ROLE_LD, form.light_director_id),
                (ROLE_ASSIST, form.light_assist_id),
                (ROLE_OBSERVER, form.observer_id),
            ):
                person = event.person_for_role(role) if event is not None else None
                field.data = person.id if person else 0

    form.set_crew_choices(users)
    return form


def _build_schedule_context(year, month, selected, submitted=None, submitted_event_id=None):
    """Everything the admin calendar fragments need for a visible month.

    A ``ScheduleEvent`` is now one service run (Main slot, Mid slot, etc.), so
    ``selected_events`` and ``slot_forms`` deliberately retain every event on
    a selected day instead of silently editing the first one.
    """
    today = today_pht()
    first, last = _month_bounds(year, month)

    events = db.session.scalars(
        db.select(ScheduleEvent)
        .where(db.func.date(ScheduleEvent.starts_at) >= first)
        .where(db.func.date(ScheduleEvent.starts_at) <= last)
        .order_by(ScheduleEvent.starts_at, ScheduleEvent.event_id)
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

    selected_events = []
    slot_forms = []
    if selected is not None:
        # Selecting an adjacent month's day must still show the correct slots.
        selected_events = db.session.scalars(
            db.select(ScheduleEvent)
            .where(db.func.date(ScheduleEvent.starts_at) == selected)
            .order_by(ScheduleEvent.starts_at, ScheduleEvent.event_id)
        ).all()
        for event in selected_events:
            active_submitted = submitted if submitted_event_id == event.event_id else None
            slot_forms.append((event, _slot_form(users, selected, event, active_submitted)))

    # The floating add-slot window is always ready. It defaults to the selected
    # day and otherwise uses today, matching the old no-JavaScript link target.
    new_slot_day = selected or today
    new_slot_form = _slot_form(
        users,
        new_slot_day,
        submitted=submitted if submitted_event_id is None else None,
    )

    drafts = db.session.scalar(
        db.select(db.func.count(ScheduleEvent.event_id))
        .where(db.func.date(ScheduleEvent.starts_at) >= first)
        .where(db.func.date(ScheduleEvent.starts_at) <= last)
        .where(ScheduleEvent.published_at.is_(None))
    )
    draft_count = drafts or 0
    service_count = len(events)
    published_count = sum(1 for event in events if event.is_published)

    return {
        "year": year,
        "month": month,
        "month_name": MONTH_NAMES[month - 1],
        "weeks": weeks,
        "events_by_day": events_by_day,
        "today": today,
        "selected": selected,
        "selected_events": selected_events,
        "slot_forms": slot_forms,
        "new_slot_day": new_slot_day,
        "new_slot_form": new_slot_form,
        "users": users,
        "roles": (ROLE_LD, ROLE_ASSIST, ROLE_OBSERVER),
        "role_abbr": ROLE_ABBR,
        "prev_month": _shift_month(year, month, -1),
        "next_month": _shift_month(year, month, 1),
        "service_count": service_count,
        "published_count": published_count,
        "draft_count": draft_count,
        "now": utcnow(),
    }


def _fragments(context):
    return {
        "sidebar_html": render_template("admin/partials/schedule_sidebar.html", **context),
        "calendar_html": render_template("admin/partials/calendar.html", **context),
        "editor_html": render_template("admin/partials/day_editor.html", **context),
        "slot_modal_html": render_template("admin/partials/slot_modal.html", **context),
        "actions_html": render_template("admin/partials/publish_all.html", **context),
        "selected": context["selected"].isoformat() if context["selected"] else None,
    }


def _schedule_reply(
    message,
    category,
    year,
    month,
    selected,
    submitted=None,
    submitted_event_id=None,
):
    """JSON fragments for the fetch UI, or a normal redirect without JS."""
    if _wants_fragments():
        context = _build_schedule_context(
            year,
            month,
            selected,
            submitted=submitted,
            submitted_event_id=submitted_event_id,
        )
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
    """Month calendar; clicking a day opens its service-slot editor in place."""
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


@admin_bp.route("/schedule/export.xlsx")
@admin_required
def export_schedule():
    """Download the visible calendar month as a print-ready Excel roster."""
    today = today_pht()
    try:
        year = int(request.args.get("year", today.year))
        month = int(request.args.get("month", today.month))
        if not 1 <= month <= 12 or not 2000 <= year <= 2100:
            raise ValueError
    except (TypeError, ValueError):
        year, month = today.year, today.month

    first, last = _month_bounds(year, month)
    events = db.session.scalars(
        db.select(ScheduleEvent)
        .options(
            selectinload(ScheduleEvent.assignments).selectinload(
                ScheduleAssignment.user
            )
        )
        .where(db.func.date(ScheduleEvent.starts_at) >= first)
        .where(db.func.date(ScheduleEvent.starts_at) <= last)
        .order_by(ScheduleEvent.starts_at, ScheduleEvent.event_id)
    ).unique().all()

    workbook = build_schedule_workbook(events, year, month)
    filename = f"lights-team-{MONTH_NAMES[month - 1].lower()}-{year}-schedule.xlsx"
    return send_file(
        workbook,
        as_attachment=True,
        download_name=filename,
        mimetype=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        max_age=0,
    )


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
    """Create or update one service slot and its three lighting roles."""
    users = db.session.scalars(db.select(User)).all()
    users_by_id = {user.id: user for user in users}

    prefix = _safe_form_prefix(request.form.get("_form_prefix"))
    form = ScheduleEventForm(prefix=prefix)
    form.set_crew_choices(users)

    try:
        day = date.fromisoformat((form.day.data or "").strip()) if form.day.data else None
    except ValueError:
        day = None

    try:
        event_id = int(form.event_id.data or 0) or None
    except (TypeError, ValueError):
        event_id = None

    if not form.validate_on_submit():
        messages = " ".join(err for errs in form.errors.values() for err in errs)
        anchor = day or today_pht()
        return _schedule_reply(
            messages or "That service slot could not be saved.",
            "error",
            anchor.year,
            anchor.month,
            day,
            submitted=form,
            submitted_event_id=event_id,
        )

    if day is None:
        today = today_pht()
        return _schedule_reply(
            "Pick a day from the calendar first.",
            "error",
            today.year,
            today.month,
            None,
            submitted=form,
            submitted_event_id=event_id,
        )

    starts_at = form.starts_at.data or datetime.combine(day, time(hour=8))
    if starts_at.date() != day:
        return _schedule_reply(
            "The service time must stay on the calendar date you selected.",
            "error",
            day.year,
            day.month,
            day,
            submitted=form,
            submitted_event_id=event_id,
        )

    chosen, error = _assignments_for(form, users_by_id)
    if error:
        return _schedule_reply(
            error,
            "error",
            day.year,
            day.month,
            day,
            submitted=form,
            submitted_event_id=event_id,
        )

    event = db.session.get(ScheduleEvent, event_id) if event_id else None
    if event_id and event is None:
        abort(404)
    if event is not None and event.event_date != day:
        return _schedule_reply(
            "That slot no longer belongs to this calendar day.",
            "error",
            day.year,
            day.month,
            day,
        )

    if event is None:
        event = ScheduleEvent(created_by_id=current_user.id, created_at=utcnow())
        db.session.add(event)

    was_published = event.is_published
    old_details = (
        event.title,
        event.slot_name,
        event.starts_at,
        event.venue,
        event.notes or "",
    ) if was_published else None

    event.title = form.title.data.strip()
    event.slot_name = form.slot_name.data.strip()
    event.starts_at = starts_at
    event.venue = form.venue.data
    event.notes = (form.notes.data or "").strip()
    details_changed = old_details is not None and old_details != (
        event.title,
        event.slot_name,
        event.starts_at,
        event.venue,
        event.notes,
    )

    existing = {assignment.role: assignment for assignment in event.assignments}
    chosen_by_role = {role: user for role, user in chosen}
    new_assignments = []
    removed_assignments = []
    retained_assignments = []

    for role, current in existing.items():
        replacement = chosen_by_role.get(role)
        if replacement is None or current.user_id != replacement.id:
            removed_assignments.append((role, current.user))
            db.session.delete(current)
        else:
            retained_assignments.append((role, current.user))

    for role, user in chosen:
        current = existing.get(role)
        if current is not None and current.user_id == user.id:
            continue
        db.session.add(
            ScheduleAssignment(
                event=event,
                user_id=user.id,
                role=role,
                status=STATUS_PENDING if was_published else STATUS_DRAFT,
                responded_at=None,
            )
        )
        new_assignments.append((role, user))

    db.session.flush()

    # Changes to a published slot need the incoming crew member to answer again;
    # a removed member gets an explicit heads-up instead of silently vanishing.
    if was_published:
        for role, user in new_assignments:
            notify(
                user.id,
                f"You have been assigned as {role} for {event.schedule_label} on "
                f"{day:%b %d, %Y}. Please confirm.",
                url_for("main.my_schedule", date=day.isoformat()),
            )
        for role, user in removed_assignments:
            if user is not None:
                notify(
                    user.id,
                    f"You are no longer scheduled as {role} for {event.schedule_label} on "
                    f"{day:%b %d, %Y}.",
                    url_for("main.my_schedule", date=day.isoformat()),
                )
        if details_changed:
            for _role, user in retained_assignments:
                if user is not None:
                    notify(
                        user.id,
                        f"The details for {event.schedule_label} on {day:%b %d, %Y} "
                        "were updated. Please review your service slot.",
                        url_for("main.my_schedule", date=day.isoformat()),
                    )
        if details_changed or new_assignments or removed_assignments:
            log_activity(
                current_user,
                "updated",
                f"{event.schedule_label} on {day:%b %d}",
                url_for("admin.schedule", date=day.isoformat()),
            )

    db.session.commit()

    message = f"Saved {event.schedule_label} on {day:%b %d, %Y}."
    if not was_published:
        message += " Publish this slot when the crew is ready to confirm."
    return _schedule_reply(message, "success", day.year, day.month, day)


@admin_bp.route("/schedule/<int:event_id>/publish", methods=["POST"])
@admin_required
def publish_event(event_id):
    """Make one service slot visible to members and ask them to confirm."""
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
            f"You are scheduled as {assignment.role} for {event.schedule_label} on "
            f"{event.starts_at:%b %d, %Y}. Please confirm.",
            url_for("main.my_schedule", date=day.isoformat()),
        )

    log_activity(
        current_user,
        "published",
        f"{event.schedule_label} on {day:%b %d} ({len(event.assignments)} crew asked to confirm)",
        url_for("admin.schedule", date=day.isoformat()),
    )
    db.session.commit()
    return _schedule_reply(
        f"{event.slot_label} on {day:%b %d} published — {len(event.assignments)} member(s) notified.",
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
            "That member already holds another role in this service slot.",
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
            f"You have been swapped in as {role} for {event.schedule_label} on "
            f"{event.starts_at:%b %d, %Y}. Please confirm.",
            url_for("main.my_schedule", date=day.isoformat()),
        )
        if previous is not None:
            notify(
                previous.id,
                f"You have been swapped out of {role} for {event.schedule_label} on "
                f"{event.starts_at:%b %d, %Y}.",
                url_for("main.my_schedule", date=day.isoformat()),
            )

    log_activity(
        current_user,
        "swapped",
        f"{role} on {event.schedule_label} ({day:%b %d}): "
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
    """Publish every draft service slot in the visible month."""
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
                f"You are scheduled as {assignment.role} for {event.schedule_label} on "
                f"{event.starts_at:%b %d, %Y}. Please confirm.",
                url_for("main.my_schedule", date=event.event_date.isoformat()),
            )
            notified += 1

    if drafts:
        log_activity(
            current_user,
            "published",
            f"{len(drafts)} service slot(s) in the {MONTH_NAMES[month - 1]} schedule "
            f"({notified} notification{'s' if notified != 1 else ''})",
            url_for("admin.schedule", year=year, month=month),
        )

    db.session.commit()

    if drafts:
        message = (
            f"Published {len(drafts)} service slot(s) for {MONTH_NAMES[month - 1]} — "
            f"{notified} member(s) notified."
        )
        category = "success"
    else:
        message = "There were no draft service slots to publish."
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
    title = event.schedule_label
    db.session.delete(event)
    log_activity(
        current_user,
        "removed",
        f"{title} on {day:%b %d}",
        url_for("admin.schedule", year=day.year, month=day.month),
    )
    db.session.commit()
    # Keep the selected date open: another slot may remain there, and an empty
    # day should immediately offer the add-slot form.
    return _schedule_reply(
        f"{title} removed from the schedule.", "success", day.year, day.month, day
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
