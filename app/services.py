"""Shared lookups and transactional helpers used by more than one page."""

from app.constants import (
    MAX_MEMBER_ID_SEQUENCE,
    MEMBER_ID_PATTERN,
    satellite_code_for_location,
    validate_graduation_year,
    validate_permanent_member_id,
)
from app.extensions import db
from app.models import ChecklistReport, MemberIdSequence, User
from app.utils import today_pht


def _highest_allocated_sequence(graduation_year, satellite_code):
    """Read existing IDs when a new year/satellite counter is first needed."""
    highest = 0
    member_ids = db.session.scalars(
        db.select(User.member_id).where(
            User.member_id.like(f"{graduation_year}-{satellite_code}-%")
        )
    )
    for member_id in member_ids:
        match = MEMBER_ID_PATTERN.fullmatch(member_id or "")
        if (
            match
            and int(match.group("batch")) == graduation_year
            and match.group("satellite") == satellite_code
        ):
            highest = max(highest, int(match.group("sequence")))
    return highest


def allocate_member_id(graduation_year, location):
    """Reserve the next permanent ID for a graduation-year/satellite pair.

    Every satellite has its own four-digit sequence for each graduation year;
    member and administrator permissions never affect the issued identity. A
    persistent counter makes allocation stable after restarts and starts above
    any pre-existing IDs at the same satellite.
    """
    graduation_year = validate_graduation_year(graduation_year)
    satellite_code = satellite_code_for_location(location)
    sequence = db.session.execute(
        db.select(MemberIdSequence)
        .where(
            MemberIdSequence.graduation_year == graduation_year,
            MemberIdSequence.satellite_code == satellite_code,
        )
        .with_for_update()
    ).scalar_one_or_none()

    if sequence is None:
        sequence = MemberIdSequence(
            graduation_year=graduation_year,
            satellite_code=satellite_code,
            last_sequence=_highest_allocated_sequence(graduation_year, satellite_code),
        )
        db.session.add(sequence)
        db.session.flush()

    next_sequence = sequence.last_sequence + 1
    if next_sequence > MAX_MEMBER_ID_SEQUENCE:
        raise ValueError(
            f"{location} has reached its {MAX_MEMBER_ID_SEQUENCE:,} account limit "
            f"for the {graduation_year} graduation year."
        )

    sequence.last_sequence = next_sequence
    member_id = f"{graduation_year}-{satellite_code}-{next_sequence:04d}"
    return validate_permanent_member_id(member_id, location=location)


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
