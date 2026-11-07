from app.constants import LOCATIONS
from app.extensions import db
from app.utils import utcnow


# Which checklist items were signed off in a given report.
report_items = db.Table(
    "checklist_report_item",
    db.Column(
        "report_id",
        db.Integer,
        db.ForeignKey("checklist_report.report_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "checklist_item_id",
        db.Integer,
        db.ForeignKey("checklist_item.checklist_item_id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class ChecklistItem(db.Model):
    checklist_item_id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(150), nullable=False)
    is_done = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    completed_by_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )

    completed_by = db.relationship("User", foreign_keys=[completed_by_id])


# Locations that submit checklists (imported above from app.constants), the
# single source of truth for the form select, the overview card, and the admin
# status page.


class ChecklistReport(db.Model):
    VENUES = LOCATIONS

    report_id = db.Column(db.Integer, primary_key=True)
    operator = db.Column(db.String(100), nullable=False)
    service_date = db.Column(db.Date, nullable=False, index=True)
    venue = db.Column(db.String(40), nullable=False, default=VENUES[0])
    system_open_time = db.Column(db.Time, nullable=True)
    system_off_time = db.Column(db.Time, nullable=True)
    photo_filename = db.Column(db.String(255), nullable=True)
    photo_original_name = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    submitted_by_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )

    submitted_by = db.relationship("User", foreign_keys=[submitted_by_id])
    items = db.relationship(
        "ChecklistItem",
        secondary=report_items,
        backref=db.backref("reports", lazy=True),
        lazy="selectin",
    )

    @property
    def has_photo(self):
        return bool(self.photo_filename)
