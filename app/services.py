"""Shared lookups used by more than one page."""

from app.extensions import db
from app.models import ChecklistReport
from app.utils import today_pht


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
