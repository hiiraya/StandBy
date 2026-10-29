from app.extensions import db
from app.utils import utcnow

ROLE_LD = "Light Director"
ROLE_ASSIST = "Light Assist"
ROLE_OBSERVER = "Observer"
ROLES = (ROLE_LD, ROLE_ASSIST, ROLE_OBSERVER)

# Short labels for the calendar cells.
ROLE_ABBR = {ROLE_LD: "LD", ROLE_ASSIST: "LA", ROLE_OBSERVER: "OB"}

# Draft assignments exist only inside the admin calendar; members see them once
# the day is published and they become "pending" for confirmation.
STATUS_DRAFT = "draft"
STATUS_PENDING = "pending"
STATUS_CONFIRMED = "confirmed"
STATUS_DECLINED = "declined"
STATUSES = (STATUS_DRAFT, STATUS_PENDING, STATUS_CONFIRMED, STATUS_DECLINED)


class ScheduleEvent(db.Model):
    """A service or rehearsal the admin schedules crew onto."""

    event_id = db.Column(db.Integer, primary_key=True)
    # A service can have more than one lighting roster on the same day.  The
    # title names the service (for example, “Sunday Service”); slot_name makes
    # it clear which run a crew member is serving (for example, “Main slot” or
    # “Mid slot”).  The migration backfills older events as “Main slot”; the
    # fallback in ``slot_label`` still keeps imported legacy rows readable.
    title = db.Column(db.String(150), nullable=False)
    slot_name = db.Column(db.String(80), nullable=False, default="Main slot")
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    venue = db.Column(db.String(40), nullable=False)
    notes = db.Column(db.String(255), default="")
    published_at = db.Column(db.DateTime, nullable=True)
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

    @property
    def is_published(self):
        return self.published_at is not None

    @property
    def event_date(self):
        return self.starts_at.date()

    @property
    def slot_label(self):
        """The short service-run label shown in calendars and roster cards."""
        return (self.slot_name or "").strip() or self.title

    @property
    def schedule_label(self):
        """A complete human-readable service + slot name for notifications."""
        if (self.slot_name or "").strip():
            return f"{self.title} · {self.slot_name.strip()}"
        return self.title

    def assignment_for_role(self, role):
        for assignment in self.assignments:
            if assignment.role == role:
                return assignment
        return None

    def person_for_role(self, role):
        assignment = self.assignment_for_role(role)
        return assignment.user if assignment else None

    def role_rows(self):
        """One row per role, in a stable order, for the calendar and editors."""
        return [(role, self.assignment_for_role(role)) for role in ROLES]

    @property
    def confirmed_count(self):
        return sum(1 for a in self.assignments if a.status == STATUS_CONFIRMED)

    @property
    def declined_count(self):
        return sum(1 for a in self.assignments if a.status == STATUS_DECLINED)

    @property
    def pending_count(self):
        return sum(1 for a in self.assignments if a.status == STATUS_PENDING)

    @property
    def draft_count(self):
        return sum(1 for a in self.assignments if a.status == STATUS_DRAFT)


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
