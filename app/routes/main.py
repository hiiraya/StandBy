import uuid
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from app.auth import admin_required
from app.constants import DEFAULT_MEMBER_PASSWORD
from app.extensions import db
from app.forms import (
    AvatarForm,
    ChecklistForm,
    EquipmentForm,
    IncidentForm,
    PasswordForm,
    ProfileForm,
    RemoveAvatarForm,
    ScheduleResponseForm,
)
from app.models import (
    ActivityLog,
    Attendance,
    ChecklistItem,
    ChecklistReport,
    Equipment,
    IncidentReport,
    Notification,
    ScheduleAssignment,
    ScheduleEvent,
    User,
    log_activity,
)
from app.models.incident import PRIORITY_MEDIUM
from app.models.schedule import STATUS_CONFIRMED, STATUS_DECLINED
from app.services import checklist_status
from app.utils import now_pht, utcnow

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
    """Admins land on ops; members land on their personal overview."""
    if current_user.is_admin:
        return redirect(url_for("main.overview"))
    return redirect(url_for("main.member_overview"))


@main_bp.route("/overview")
@admin_required
def overview():
    now = now_pht()
    crew_total = _scalar(db.select(db.func.count(User.id)))
    checked_in = _scalar(
        db.select(db.func.count(db.distinct(Attendance.user_id))).where(
            Attendance.checked_out_at.is_(None)
        )
    )
    # An active session is normally unique per person. De-duplicate defensively
    # while retaining the full on-board roster for the operations context panel.
    active_crew = []
    active_ids = set()
    active_records = db.session.scalars(
        db.select(Attendance)
        .where(Attendance.checked_out_at.is_(None))
        .order_by(Attendance.checked_in_at.asc())
    ).all()
    for record in active_records:
        if record.user is not None and record.user_id not in active_ids:
            active_crew.append(record.user)
            active_ids.add(record.user_id)

    checklist = checklist_status(now.date())
    gear_out, gear_total, gear_issues = _gear_totals()
    greeting = "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"

    return render_template(
        "overview.html",
        checked_in=checked_in,
        crew_total=crew_total,
        active_crew=active_crew,
        greeting=greeting,
        pending_checklists=checklist["pending"],
        checklist_total=checklist["total"],
        checklist_rows=checklist["rows"],
        gear_out=gear_out,
        gear_total=gear_total,
        gear_issues=gear_issues,
        verse=VERSE,
        **overview_digest(now),
    )


def _member_assignments(statement=None):
    """Base query for the signed-in person's published service slots."""
    query = db.select(ScheduleAssignment) if statement is None else statement
    return query.join(ScheduleAssignment.event).where(
        ScheduleAssignment.user_id == current_user.id,
        ScheduleEvent.published_at.is_not(None),
    )


@main_bp.route("/my-overview")
@login_required
def member_overview():
    """A personal landing page for crew, separate from the admin ops view."""
    now = now_pht()
    today = now.date()

    # A checklist belongs to the member's satellite for the current PHT day.
    # Once anyone at that satellite submits it, the whole local crew sees it as
    # complete instead of every person being asked to upload the same sheet.
    checklist_report = db.session.scalar(
        db.select(ChecklistReport)
        .where(
            ChecklistReport.service_date == today,
            ChecklistReport.venue == current_user.location,
        )
        .order_by(ChecklistReport.created_at.desc(), ChecklistReport.report_id.desc())
    )

    upcoming = db.session.scalars(
        _member_assignments().where(ScheduleEvent.starts_at >= now)
        .order_by(ScheduleEvent.starts_at.asc())
        .limit(5)
    ).all()
    pending_slots = [assignment for assignment in upcoming if assignment.is_pending]
    confirmed_slots = [assignment for assignment in upcoming if assignment.is_confirmed]
    greeting = "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"

    messages = db.session.scalars(
        db.select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(4)
    ).all()
    unread_messages = _scalar(
        db.select(db.func.count(Notification.notification_id)).where(
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
    )

    return render_template(
        "member_overview.html",
        verse=VERSE,
        today=today,
        now=now,
        greeting=greeting,
        checklist_report=checklist_report,
        checklist_is_complete=checklist_report is not None,
        upcoming=upcoming,
        pending_slots=pending_slots,
        confirmed_slots=confirmed_slots,
        messages=messages,
        unread_messages=unread_messages,
    )


# Priority order for the incident summary and its bars.
INCIDENT_PRIORITIES = ("Critical", "High", "Medium", "Low")


def overview_digest(now=None):
    """The at-a-glance material for the overview page.

    Incident counts, the next few scheduled services, and the activity feed of
    what other admins have changed lately — this is what fills the lower half
    of the page instead of empty space.
    """
    now = now or now_pht()

    # priority_rank is a Python property, so urgency is sorted in memory.
    open_reports = sorted(
        db.session.scalars(
            db.select(IncidentReport).where(IncidentReport.is_resolved.is_(False))
        ).all(),
        key=lambda report: (-report.priority_rank, -report.created_at.timestamp()),
    )

    counts = {priority: 0 for priority in INCIDENT_PRIORITIES}
    for report in open_reports:
        if report.priority in counts:
            counts[report.priority] += 1

    priority_rows = [
        {
            "label": priority,
            "count": counts[priority],
            "share": round(counts[priority] * 100 / len(open_reports)) if open_reports else 0,
        }
        for priority in INCIDENT_PRIORITIES
    ]

    resolved_7d = _scalar(
        db.select(db.func.count(IncidentReport.report_id)).where(
            IncidentReport.is_resolved.is_(True),
            IncidentReport.resolved_at.isnot(None),
            IncidentReport.resolved_at >= utcnow() - timedelta(days=7),
        )
    )

    # Upcoming = today onwards, in Philippine time.
    start_of_today = datetime.combine(now.date(), time.min)
    upcoming = db.session.scalars(
        db.select(ScheduleEvent)
        .where(ScheduleEvent.starts_at >= start_of_today)
        .order_by(ScheduleEvent.starts_at.asc())
        .limit(4)
    ).all()

    activity = db.session.scalars(
        db.select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(6)
    ).all()

    return {
        "incident_open": len(open_reports),
        "incident_priorities": priority_rows,
        "incident_latest": open_reports[:4],
        "incident_resolved_7d": resolved_7d,
        "upcoming_events": upcoming,
        "activity_feed": activity,
        "today": now.date(),
    }


@main_bp.route("/members")
@admin_required
def members():
    """Every account in the database, with its profile picture."""
    people = db.session.scalars(
        db.select(User).order_by(User.firstname, User.lastname)
    ).all()

    return render_template(
        "members.html",
        people=people,
        admin_count=sum(1 for person in people if person.is_admin),
        crew_count=sum(1 for person in people if not person.is_admin),
    )


@main_bp.route("/members/<int:user_id>/remove", methods=["POST"])
@admin_required
def remove_member(user_id):
    """Remove one account while keeping shared operational history usable."""
    member = db.session.get(User, user_id)
    if member is None:
        abort(404)

    if member.id == current_user.id:
        flash("You cannot remove the account you are currently using.", "error")
        return redirect(url_for("main.members"))

    if member.is_admin:
        remaining_admins = _scalar(
            db.select(db.func.count(User.id)).where(
                User.is_admin.is_(True),
                User.id != member.id,
            )
        )
        if remaining_admins == 0:
            flash("Keep at least one administrator account active.", "error")
            return redirect(url_for("main.members"))

    member_id = member.member_id
    member_name = member.full_name
    avatar_filename = member.avatar_filename

    # Private account data is removed. Shared operational records stay intact,
    # but their optional actor/reporter references become anonymous.
    db.session.execute(
        db.delete(ScheduleAssignment).where(ScheduleAssignment.user_id == member.id)
    )
    db.session.execute(db.delete(Attendance).where(Attendance.user_id == member.id))
    db.session.execute(db.delete(Notification).where(Notification.user_id == member.id))
    db.session.execute(
        db.update(ActivityLog)
        .where(ActivityLog.actor_id == member.id)
        .values(actor_id=None)
    )
    db.session.execute(
        db.update(ChecklistItem)
        .where(ChecklistItem.completed_by_id == member.id)
        .values(completed_by_id=None)
    )
    db.session.execute(
        db.update(ChecklistReport)
        .where(ChecklistReport.submitted_by_id == member.id)
        .values(submitted_by_id=None)
    )
    db.session.execute(
        db.update(IncidentReport)
        .where(IncidentReport.reported_by_id == member.id)
        .values(reported_by_id=None)
    )
    db.session.execute(
        db.update(IncidentReport)
        .where(IncidentReport.resolved_by_id == member.id)
        .values(resolved_by_id=None)
    )
    db.session.execute(
        db.update(ScheduleEvent)
        .where(ScheduleEvent.created_by_id == member.id)
        .values(created_by_id=None)
    )

    db.session.delete(member)
    log_activity(
        current_user,
        "removed a member",
        f"{member_name} ({member_id}) was removed from the directory.",
        url_for("main.members"),
    )
    db.session.commit()

    _remove_upload(AVATAR_UPLOAD_SUBDIR, avatar_filename)
    flash(f"{member_name} ({member_id}) was removed.", "success")
    return redirect(url_for("main.members"))


@main_bp.route("/members/<int:user_id>/avatar")
@login_required
def avatar(user_id):
    """Serve a profile picture from the instance folder."""
    user = db.session.get(User, user_id)
    if user is None or not user.avatar_filename:
        abort(404)

    return send_from_directory(
        _upload_dir(AVATAR_UPLOAD_SUBDIR),
        user.avatar_filename,
        max_age=300,
    )


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """The signed-in member's own details and profile picture."""
    details_form = ProfileForm(prefix="details")
    avatar_form = AvatarForm(prefix="avatar")
    remove_form = RemoveAvatarForm(prefix="remove")
    password_form = PasswordForm()

    if request.method == "POST":
        upload = request.files.get("avatar-photo")

        # The avatar picker submits itself as soon as a file is chosen.
        if upload is not None and upload.filename:
            if avatar_form.validate_on_submit():
                try:
                    stored, _original = _store_photo(upload, AVATAR_UPLOAD_SUBDIR)
                except ValueError as error:
                    db.session.rollback()
                    flash(str(error), "error")
                else:
                    _remove_upload(AVATAR_UPLOAD_SUBDIR, current_user.avatar_filename)
                    current_user.avatar_filename = stored
                    db.session.commit()
                    flash("Profile picture updated.", "success")
                    return redirect(url_for("main.profile"))
            else:
                messages = " ".join(
                    err for errs in avatar_form.errors.values() for err in errs
                )
                flash(messages or "That picture could not be uploaded.", "error")
                return redirect(url_for("main.profile"))

        elif "remove-submit" in request.form and remove_form.validate_on_submit():
            _remove_upload(AVATAR_UPLOAD_SUBDIR, current_user.avatar_filename)
            current_user.avatar_filename = None
            db.session.commit()
            flash("Profile picture removed. Your initials are shown instead.", "success")
            return redirect(url_for("main.profile"))

        elif "details-submit" in request.form and details_form.validate_on_submit():
            email = details_form.email.data.strip().lower()
            taken = db.session.scalar(
                db.select(User).where(User.email == email, User.id != current_user.id)
            )
            if taken:
                flash("Another member already uses that email.", "error")
            else:
                current_user.firstname = details_form.firstname.data.strip()
                current_user.lastname = details_form.lastname.data.strip()
                current_user.email = email
                current_user.location = details_form.location.data
                current_user.birthday = details_form.birthday.data
                current_user.phone_number = (details_form.phone_number.data or "").strip() or None
                db.session.commit()
                flash("Your details were saved.", "success")
                return redirect(url_for("main.profile"))

    if request.method == "GET":
        details_form.firstname.data = current_user.firstname
        details_form.lastname.data = current_user.lastname
        details_form.email.data = current_user.email
        details_form.birthday.data = current_user.birthday
        details_form.phone_number.data = current_user.phone_number
        details_form.location.data = current_user.location

    return render_template(
        "profile.html",
        details_form=details_form,
        avatar_form=avatar_form,
        remove_form=remove_form,
        password_form=password_form,
        forced=False,
        show_password=request.method == "GET" and request.args.get("password") == "1",
    )


@main_bp.route("/account/password", methods=["GET", "POST"])
@login_required
def account_password():
    """Choose a new password: the first-sign-in gate, or the in-page dialog."""
    form = PasswordForm()
    forced = bool(current_user.must_change_password)

    if request.method == "GET" and not forced:
        # The dialog on My Profile handles ordinary changes.
        return redirect(url_for("main.profile"))

    if request.method == "POST" and form.validate_on_submit():
        if form.new_password.data == DEFAULT_MEMBER_PASSWORD:
            form.new_password.errors.append(
                "Pick a password that is not the default one."
            )
        else:
            current_user.password_hash = generate_password_hash(form.new_password.data)
            current_user.must_change_password = False
            db.session.commit()
            message = "Password updated. You are all set."

            if request.headers.get("X-StandBy-Ajax") == "1":
                payload = {"ok": True, "message": message}
                if forced:
                    payload["redirect"] = (
                        url_for("main.overview")
                        if current_user.is_admin
                        else url_for("main.my_schedule")
                    )
                return jsonify(payload)

            flash(message, "success")
            if not forced:
                # Ordinary change from the dialog: stay on My Profile.
                return redirect(url_for("main.profile"))
            return redirect(
                url_for("main.overview") if current_user.is_admin else url_for("main.my_schedule")
            )

    if request.method == "POST":
        first_error = next(
            (err for errs in form.errors.values() for err in errs),
            "That password could not be saved.",
        )

        if request.headers.get("X-StandBy-Ajax") == "1":
            return (
                jsonify(
                    {
                        "ok": False,
                        "message": first_error,
                        "errors": {name: errs for name, errs in form.errors.items()},
                    }
                ),
                422,
            )

        if not forced:
            flash(first_error, "error")
            return redirect(url_for("main.profile"))

    return render_template("account_password.html", form=form, forced=forced)


@main_bp.route("/inventory")
@admin_required
def inventory():
    items = db.session.scalars(db.select(Equipment).order_by(Equipment.name)).all()

    form = EquipmentForm()
    form.status.choices = [
        (value, value)
        for value in (
            Equipment.IN_STORAGE,
            Equipment.CHECKED_OUT,
            Equipment.MAINTENANCE,
            Equipment.MISSING,
        )
    ]

    summary = {
        "lines": len(items),
        "units": sum(item.quantity or 0 for item in items),
        "checked_out": sum(
            item.quantity or 0
            for item in items
            if (item.status or "").strip().lower() == Equipment.CHECKED_OUT.lower()
        ),
        "flagged": sum(
            1
            for item in items
            if (item.status or "").strip().lower()
            in [value.lower() for value in Equipment.ISSUE_STATUSES]
        ),
        "in_storage": sum(
            item.quantity or 0
            for item in items
            if (item.status or "").strip().lower() == Equipment.IN_STORAGE.lower()
        ),
    }

    return render_template("inventory.html", items=items, form=form, summary=summary)


@main_bp.route("/inventory/add", methods=["POST"])
@admin_required
def inventory_add():
    form = EquipmentForm()
    form.status.choices = [
        (value, value)
        for value in (
            Equipment.IN_STORAGE,
            Equipment.CHECKED_OUT,
            Equipment.MAINTENANCE,
            Equipment.MISSING,
        )
    ]

    if not form.validate_on_submit():
        messages = " ".join(
            error for errors in form.errors.values() for error in errors
        )
        flash(messages or "That item could not be added.", "error")
        return redirect(url_for("main.inventory"))

    try:
        quantity = int(form.quantity.data)
    except (TypeError, ValueError):
        quantity = -1

    if quantity < 0:
        flash("Quantity must be a whole number of zero or more.", "error")
        return redirect(url_for("main.inventory"))

    db.session.add(
        Equipment(
            name=form.name.data.strip(),
            quantity=quantity,
            status=form.status.data,
        )
    )
    db.session.commit()
    flash(f"{form.name.data.strip()} added to the registry.", "success")
    return redirect(url_for("main.inventory"))


@main_bp.route("/inventory/<int:equipment_id>/status", methods=["POST"])
@admin_required
def inventory_set_status(equipment_id):
    item = db.session.get(Equipment, equipment_id)
    if item is None:
        abort(404)

    new_status = request.form.get("status", "")
    allowed = {
        Equipment.IN_STORAGE,
        Equipment.CHECKED_OUT,
        Equipment.MAINTENANCE,
        Equipment.MISSING,
    }
    if new_status not in allowed:
        flash("That is not a valid status.", "error")
        return redirect(url_for("main.inventory"))

    item.status = new_status
    db.session.commit()
    flash(f"{item.name} marked {new_status}.", "success")
    return redirect(url_for("main.inventory"))


@main_bp.route("/schedule")
@admin_required
def schedule():
    """The ops schedule lives in the admin blueprint."""
    return redirect(url_for("admin.schedule"))


# Magic bytes for the image types the checklist accepts.
IMAGE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
)

UPLOAD_SUBDIR = "uploads/checklist"
INCIDENT_UPLOAD_SUBDIR = "uploads/incidents"
AVATAR_UPLOAD_SUBDIR = "uploads/avatars"


def _upload_dir(subdir):
    folder = Path(current_app.instance_path) / subdir
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _checklist_upload_dir():
    return _upload_dir(UPLOAD_SUBDIR)


def _remove_upload(subdir, filename):
    """Delete a stored upload, ignoring anything already gone."""
    if not filename:
        return
    try:
        (_upload_dir(subdir) / filename).unlink()
    except OSError:
        pass


def _looks_like_image(head):
    return any(head.startswith(signature) for signature, _ in IMAGE_SIGNATURES)


def _store_photo(photo, subdir=UPLOAD_SUBDIR):
    """Save an uploaded PNG/JPG and return (stored name, original name).

    Returns (None, None) when no file was supplied. Raises ValueError with a
    user-facing message when the upload is not an acceptable image.
    """
    if photo is None or not photo.filename:
        return None, None

    original = secure_filename(photo.filename)
    suffix = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if suffix not in {"png", "jpg", "jpeg"}:
        raise ValueError("Upload a PNG or JPG photo.")

    head = photo.stream.read(8)
    photo.stream.seek(0)
    if not _looks_like_image(head):
        raise ValueError("That file is not a PNG or JPG image.")

    photo.stream.seek(0, 2)
    size = photo.stream.tell()
    photo.stream.seek(0)
    if size > current_app.config["MAX_UPLOAD_BYTES"]:
        limit_mb = current_app.config["MAX_UPLOAD_BYTES"] // (1024 * 1024)
        raise ValueError(f"That photo is larger than {limit_mb} MB.")

    stored = f"{uuid.uuid4().hex}.{suffix}"
    photo.save(_upload_dir(subdir) / stored)
    return stored, original


@main_bp.route("/checklist", methods=["GET", "POST"])
@login_required
def checklist():
    form = ChecklistForm()

    if request.method == "GET":
        form.operator.data = form.operator.data or (
            f"{current_user.firstname} {current_user.lastname}".strip()
        )

    if form.validate_on_submit():
        try:
            stored_name, original_name = _store_photo(form.photo.data)
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        else:
            report = ChecklistReport(
                operator=form.operator.data.strip(),
                service_date=form.service_date.data,
                venue=form.venue.data,
                system_open_time=form.system_open_time.data,
                system_off_time=form.system_off_time.data,
                photo_filename=stored_name,
                photo_original_name=original_name,
                submitted_by_id=current_user.id,
                created_at=utcnow(),
            )
            db.session.add(report)
            db.session.commit()
            flash(
                f"Checklist photo submitted for {report.service_date:%b %d, %Y} "
                f"({report.venue}).",
                "success",
            )
            return redirect(url_for("main.checklist"))

    reports = db.session.scalars(
        db.select(ChecklistReport)
        .order_by(ChecklistReport.service_date.desc(), ChecklistReport.report_id.desc())
        .limit(12)
    ).all()

    return render_template("checklist.html", form=form, reports=reports)


@main_bp.route("/checklist/photo/<int:report_id>")
@login_required
def checklist_photo(report_id):
    report = db.session.get(ChecklistReport, report_id)
    if report is None or not report.photo_filename:
        abort(404)
    return send_from_directory(
        _checklist_upload_dir(),
        report.photo_filename,
        download_name=report.photo_original_name or report.photo_filename,
    )


# ---------------------------------------------------------------------------
# My Schedule (members): confirm or decline the slots an admin assigned.
# ---------------------------------------------------------------------------


MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def _month_bounds(year, month):
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def _shift_month(year, month, delta):
    index = (year * 12 + (month - 1)) + delta
    return index // 12, index % 12 + 1


def _month_weeks(first, last):
    """Monday-first calendar rows used by the personal schedule."""
    weeks = []
    week = [None] * first.weekday()
    for day in range(1, last.day + 1):
        week.append(day)
        if len(week) == 7:
            weeks.append(week)
            week = []
    if week:
        weeks.append(week + [None] * (7 - len(week)))
    return weeks


def _read_schedule_date(raw):
    try:
        return date.fromisoformat((raw or "").strip()) if raw else None
    except ValueError:
        return None


@main_bp.route("/my-schedule")
@login_required
def my_schedule():
    """A member's assigned published slots in a roster-style month calendar."""
    now = now_pht()
    requested = _read_schedule_date(request.args.get("date"))
    anchor = requested or now.date()

    try:
        year = int(request.args.get("year", anchor.year))
        month = int(request.args.get("month", anchor.month))
        if not 1 <= month <= 12 or not 2000 <= year <= 2100:
            raise ValueError
    except (TypeError, ValueError):
        year, month = anchor.year, anchor.month

    first, last = _month_bounds(year, month)
    month_assignments = db.session.scalars(
        _member_assignments()
        .where(ScheduleEvent.starts_at >= datetime.combine(first, time.min))
        .where(ScheduleEvent.starts_at < datetime.combine(last + timedelta(days=1), time.min))
        .order_by(ScheduleEvent.starts_at.asc(), ScheduleAssignment.assignment_id.asc())
    ).all()

    assignments_by_day = {}
    for assignment in month_assignments:
        assignments_by_day.setdefault(assignment.event.starts_at.day, []).append(assignment)

    # Opening the page should lead with a useful roster if one exists.  Month
    # navigation without a date picks the first assigned run in that month;
    # an otherwise empty month keeps a harmless in-month date selected.
    selected = requested
    if selected is None:
        selected_assignment = next(
            (row for row in month_assignments if row.event.starts_at >= now),
            month_assignments[0] if month_assignments else None,
        )
        if selected_assignment is not None:
            selected = selected_assignment.event.event_date
        elif year == now.year and month == now.month:
            selected = now.date()
        else:
            selected = first

    selected_assignments = [
        assignment
        for assignment in month_assignments
        if assignment.event.event_date == selected
    ]
    if selected and not selected_assignments and not (selected.year == year and selected.month == month):
        selected_assignments = db.session.scalars(
            _member_assignments()
            .where(db.func.date(ScheduleEvent.starts_at) == selected)
            .order_by(ScheduleEvent.starts_at.asc(), ScheduleAssignment.assignment_id.asc())
        ).all()

    upcoming_count = sum(
        1 for assignment in month_assignments if assignment.event.starts_at >= now
    )
    pending_count = sum(
        1
        for assignment in month_assignments
        if assignment.event.starts_at >= now and assignment.is_pending
    )

    return render_template(
        "my_schedule.html",
        year=year,
        month=month,
        month_name=MONTH_NAMES[month - 1],
        weeks=_month_weeks(first, last),
        first=first,
        last=last,
        prev_month=_shift_month(year, month, -1),
        next_month=_shift_month(year, month, 1),
        today=now.date(),
        now=now,
        assignments_by_day=assignments_by_day,
        selected=selected,
        selected_assignments=selected_assignments,
        upcoming_count=upcoming_count,
        pending_count=pending_count,
    )


def _my_schedule_return_url():
    """Keep a response on the selected calendar day when JavaScript is off."""
    selected = _read_schedule_date(request.form.get("return_date"))
    if selected is not None:
        return url_for("main.my_schedule", date=selected.isoformat())
    return url_for("main.my_schedule")


@main_bp.route("/my-schedule/<int:assignment_id>/respond", methods=["POST"])
@login_required
def respond_assignment(assignment_id):
    assignment = db.session.get(ScheduleAssignment, assignment_id)
    if assignment is None:
        abort(404)
    # Members may only answer for themselves.
    if assignment.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    form = ScheduleResponseForm()
    if not form.validate_on_submit():
        flash("That response could not be saved.", "error")
        return redirect(_my_schedule_return_url())

    if form.action.data == "confirm":
        assignment.status = STATUS_CONFIRMED
        assignment.reason = None
        flash("Thanks — your slot is confirmed.", "success")
    else:
        reason = (form.reason.data or "").strip()
        if not reason:
            flash("Add a short reason so the admin can arrange a swap.", "error")
            return redirect(_my_schedule_return_url())
        assignment.status = STATUS_DECLINED
        assignment.reason = reason
        flash("Marked as unavailable. The admin will arrange a swap.", "warning")

    assignment.responded_at = utcnow()
    db.session.commit()
    return redirect(_my_schedule_return_url())


# ---------------------------------------------------------------------------
# Incident reports: every member can log one; admins triage them.
# ---------------------------------------------------------------------------


@main_bp.route("/incidents", methods=["GET", "POST"])
@login_required
def incidents():
    """Members log a problem and see the ones they reported."""
    form = IncidentForm()

    # Radio groups should land on a sensible, deliberate default without
    # overwriting a member's selection after a validation error.
    if request.method == "GET":
        form.priority.data = form.priority.data or PRIORITY_MEDIUM
        form.location.data = form.location.data or current_user.location

    if form.validate_on_submit():
        try:
            stored_name, original_name = _store_photo(
                form.photo.data, subdir=INCIDENT_UPLOAD_SUBDIR
            )
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        else:
            report = IncidentReport(
                title=form.title.data.strip(),
                priority=form.priority.data,
                location=form.location.data,
                description=form.description.data.strip(),
                photo_filename=stored_name,
                photo_original_name=original_name,
                reported_by_id=current_user.id,
                created_at=utcnow(),
            )
            db.session.add(report)
            db.session.commit()
            flash("Incident report submitted. The admins have been notified.", "success")
            return redirect(url_for("main.incidents"))

    mine = db.session.scalars(
        db.select(IncidentReport)
        .where(IncidentReport.reported_by_id == current_user.id)
        .order_by(IncidentReport.created_at.desc())
        .limit(20)
    ).all()

    return render_template("incidents.html", form=form, reports=mine)


@main_bp.route("/incidents/photo/<int:report_id>")
@login_required
def incident_photo(report_id):
    report = db.session.get(IncidentReport, report_id)
    if report is None or not report.photo_filename:
        abort(404)
    # Reporters can see their own photo; admins can see all of them.
    if report.reported_by_id != current_user.id and not current_user.is_admin:
        abort(403)
    return send_from_directory(
        _upload_dir(INCIDENT_UPLOAD_SUBDIR),
        report.photo_filename,
        download_name=report.photo_original_name or report.photo_filename,
    )


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------


@main_bp.route("/notifications")
@login_required
def notifications():
    """Everything the member has been told, newest first."""
    items = db.session.scalars(
        db.select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
    ).all()

    # Opening the page counts as reading them.
    unread = [item for item in items if not item.is_read]
    for item in unread:
        item.is_read = True
    if unread:
        db.session.commit()

    return render_template("notifications.html", items=items, unread_count=len(unread))


@main_bp.route("/notifications/<int:notification_id>")
@login_required
def open_notification(notification_id):
    item = db.session.get(Notification, notification_id)
    if item is None or item.user_id != current_user.id:
        abort(404)
    if not item.is_read:
        item.is_read = True
        db.session.commit()
    return redirect(item.link or url_for("main.notifications"))
