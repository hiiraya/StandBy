from app.extensions import db
from app.utils import utcnow

ROLE_LD = "Light Director"
ROLE_ASSIST = "Light Assist"
ROLES = (ROLE_LD, ROLE_ASSIST)

STATUS_PENDING = "pending"
STATUS_CONFIRMED = "confirmed"
STATUS_DECLINED = "declined"
STATUSES = (STATUS_PENDING, STATUS_CONFIRMED, STATUS_DECLINED)


class ScheduleEvent(db.Model):
    """A service or rehearsal the admin schedules crew onto."""

    event_id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    venue = db.Column(db.String(40), nullable=False)
    notes = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    created_by_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )

    created_by = db.relationship("User", foreign_keys=[created_by_id])
    assignments = db.relationship(
        "ScheduleAssignment",
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="ScheduleAssignment.role",
    )

    def assignments_for(self, role):
        return [a for a in self.assignments if a.role == role]

    @property
    def confirmed_count(self):
        return sum(1 for a in self.assignments if a.status == STATUS_CONFIRMED)

    @property
    def declined_count(self):
        return sum(1 for a in self.assignments if a.status == STATUS_DECLINED)

    @property
    def pending_count(self):
        return sum(1 for a in self.assignments if a.status == STATUS_PENDING)


class ScheduleAssignment(db.Model):
    """One member's slot on one event, and their answer to it."""

    __tablename__ = "schedule_assignment"
    __table_args__ = (
        db.UniqueConstraint("event_id", "user_id", name="uq_assignment_event_user"),
    )

    assignment_id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(
        db.Integer,
        db.ForeignKey("schedule_event.event_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False, index=True
    )
    role = db.Column(db.String(30), nullable=False, default=ROLE_ASSIST)
    status = db.Column(db.String(20), nullable=False, default=STATUS_PENDING)
    reason = db.Column(db.Text, nullable=True)
    responded_at = db.Column(db.DateTime, nullable=True)

    event = db.relationship("ScheduleEvent", back_populates="assignments")
    user = db.relationship(
        "User", backref=db.backref("schedule_assignments", lazy=True)
    )

    @property
    def is_pending(self):
        return self.status == STATUS_PENDING

    @property
    def is_confirmed(self):
        return self.status == STATUS_CONFIRMED

    @property
    def is_declined(self):
        return self.status == STATUS_DECLINED
