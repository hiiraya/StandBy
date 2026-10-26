from app.extensions import db
from app.utils import utcnow

# Priority scale for incident reports, most urgent last.
PRIORITY_LOW = "Low"
PRIORITY_MEDIUM = "Medium"
PRIORITY_HIGH = "High"
PRIORITY_CRITICAL = "Critical"
PRIORITIES = (PRIORITY_LOW, PRIORITY_MEDIUM, PRIORITY_HIGH, PRIORITY_CRITICAL)


class IncidentReport(db.Model):
    """A problem a member logs; admins triage by priority."""

    report_id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    priority = db.Column(db.String(20), nullable=False, default=PRIORITY_MEDIUM)
    location = db.Column(db.String(40), nullable=False)
    description = db.Column(db.Text, nullable=False)
    photo_filename = db.Column(db.String(255), nullable=True)
    photo_original_name = db.Column(db.String(255), nullable=True)
    is_resolved = db.Column(db.Boolean, nullable=False, default=False)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolved_by_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )
    reported_by_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    reported_by = db.relationship("User", foreign_keys=[reported_by_id])
    resolved_by = db.relationship("User", foreign_keys=[resolved_by_id])

    @property
    def has_photo(self):
        return bool(self.photo_filename)

    @property
    def priority_rank(self):
        """Lower is more urgent, for sorting."""
        return PRIORITIES.index(self.priority) if self.priority in PRIORITIES else 99
