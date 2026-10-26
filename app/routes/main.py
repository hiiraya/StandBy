import uuid
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.extensions import db
from app.forms import ChecklistForm
from app.models import (
    Attendance,
    ChecklistItem,
    ChecklistReport,
    Equipment,
    User,
)
from app.utils import utcnow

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


# Magic bytes for the image types the checklist accepts.
IMAGE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
)

UPLOAD_SUBDIR = "uploads/checklist"


def _checklist_upload_dir():
    folder = Path(current_app.instance_path) / UPLOAD_SUBDIR
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _looks_like_image(head):
    return any(head.startswith(signature) for signature, _ in IMAGE_SIGNATURES)


def _store_photo(photo):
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
    photo.save(_checklist_upload_dir() / stored)
    return stored, original


def _checked_item_ids():
    ids = []
    for raw in request.form.getlist("items"):
        try:
            ids.append(int(raw))
        except (TypeError, ValueError):
            continue
    if not ids:
        return []
    return list(
        db.session.scalars(
            db.select(ChecklistItem.checklist_item_id).where(
                ChecklistItem.checklist_item_id.in_(ids)
            )
        )
    )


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
            selected = _checked_item_ids()
            report = ChecklistReport(
                operator=form.operator.data.strip(),
                service_date=form.service_date.data,
                venue=form.venue.data,
                photo_filename=stored_name,
                photo_original_name=original_name,
                submitted_by_id=current_user.id,
                created_at=utcnow(),
                items=list(
                    db.session.scalars(
                        db.select(ChecklistItem).where(
                            ChecklistItem.checklist_item_id.in_(selected)
                        )
                    )
                )
                if selected
                else [],
            )
            db.session.add(report)

            # Keep the item state (and the overview card) in step with this
            # submission: ticked items are done, everything else is pending.
            now = utcnow()
            for item in db.session.scalars(db.select(ChecklistItem)):
                done = item.checklist_item_id in selected
                item.is_done = done
                item.completed_at = now if done else None
                item.completed_by_id = current_user.id if done else None

            db.session.commit()
            flash(
                f"Checklist saved for {report.service_date:%b %d, %Y} "
                f"({report.venue}) \u2014 {len(report.items)} item(s) signed off.",
                "success",
            )
            return redirect(url_for("main.checklist"))

    items = db.session.scalars(
        db.select(ChecklistItem).order_by(ChecklistItem.checklist_item_id)
    ).all()
    reports = db.session.scalars(
        db.select(ChecklistReport)
        .order_by(ChecklistReport.service_date.desc(), ChecklistReport.report_id.desc())
        .limit(8)
    ).all()

    return render_template(
        "checklist.html",
        form=form,
        items=items,
        reports=reports,
        checked_ids={item.checklist_item_id for item in items if item.is_done},
    )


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
