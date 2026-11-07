"""Shared lookups and transactional helpers used by more than one page."""

from app.constants import (
    MAX_MEMBER_ID_SEQUENCE,
    MEMBER_ID_PATTERN,
    validate_graduation_year,
    validate_permanent_member_id,
)
from app.extensions import db
from app.models import ChecklistReport, MemberIdSequence, User
from app.utils import today_pht


def _highest_allocated_sequence(graduation_year):
    """Read legacy or seed IDs when a counter is first needed for a year."""
    highest = 0
    member_ids = db.session.scalars(
        db.select(User.member_id).where(User.member_id.like(f"{graduation_year}-%"))
    )
    for member_id in member_ids:
        match = MEMBER_ID_PATTERN.fullmatch(member_id or "")
        if match and int(match.group("batch")) == graduation_year:
            highest = max(highest, int(match.group("sequence")))
    return highest


def allocate_member_id(graduation_year, is_admin):
    """Reserve the next permanent ID for a new account.

    The number is monotonic across all accounts in one graduation year; the
    type digit still records whether this particular account is a member (1)
    or administrator (2). A persistent counter makes allocation stable after
    restarts and starts above any pre-existing permanent IDs.
    """
    graduation_year = validate_graduation_year(graduation_year)
    sequence = db.session.execute(
        db.select(MemberIdSequence)
        .where(MemberIdSequence.graduation_year == graduation_year)
        .with_for_update()
    ).scalar_one_or_none()

    if sequence is None:
        sequence = MemberIdSequence(
            graduation_year=graduation_year,
            last_sequence=_highest_allocated_sequence(graduation_year),
        )
        db.session.add(sequence)
        db.session.flush()

    next_sequence = sequence.last_sequence + 1
    if next_sequence > MAX_MEMBER_ID_SEQUENCE:
        raise ValueError(
            f"The {graduation_year} batch has reached its {MAX_MEMBER_ID_SEQUENCE:,} account limit."
        )

    sequence.last_sequence = next_sequence
    account_type = "2" if is_admin else "1"
    member_id = f"{graduation_year}-{account_type}-{next_sequence:05d}"
    return validate_permanent_member_id(member_id, is_admin=is_admin)


def checklist_status(day=None):
    """Return one row per location describing today's checklist submission.

    A location counts as submitted when a checklist report exists for it with a
    ``service_date`` matching ``day`` (today by default). If several were
    submitted, the most recent one wins.
    """
    day = day or today_pht()

    reports = db.session.scalars(
        db.select(ChecklistReport)
        .where(ChecklistReport.service_date == day)
        .order_by(ChecklistReport.created_at.desc(), ChecklistReport.report_id.desc())
    ).all()

    latest_by_venue = {}
    for report in reports:
        latest_by_venue.setdefault(report.venue, report)

    rows = [
        {
            "location": location,
            "report": latest_by_venue.get(location),
            "submitted": location in latest_by_venue,
        }
        for location in ChecklistReport.VENUES
    ]

    return {
        "day": day,
        "rows": rows,
        "pending": [row for row in rows if not row["submitted"]],
        "submitted": [row for row in rows if row["submitted"]],
        "total": len(rows),
    }


def latest_report_by_location():
    """Most recent checklist report for each location, regardless of date."""
    reports = db.session.scalars(
        db.select(ChecklistReport)
        .order_by(ChecklistReport.created_at.desc(), ChecklistReport.report_id.desc())
    ).all()

    latest = {}
    for report in reports:
        latest.setdefault(report.venue, report)
    return latest


def recent_reports(limit=10):
    return db.session.scalars(
        db.select(ChecklistReport)
        .order_by(ChecklistReport.service_date.desc(), ChecklistReport.report_id.desc())
        .limit(limit)
    ).all()
