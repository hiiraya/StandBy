from app.extensions import db
from app.utils import utcnow


class ActivityLog(db.Model):
    """One line of the admin activity feed on the overview page.

    Written whenever an administrator changes something the rest of the team
    should know about: publishing a schedule, swapping crew, adding a member,
    resolving an incident, or touching the inventory.
    """

    __tablename__ = "activity_log"

    log_id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )
    action = db.Column(db.String(60), nullable=False)
    detail = db.Column(db.String(255), nullable=False)
    link = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    actor = db.relationship("User", foreign_keys=[actor_id])

    @property
    def actor_name(self):
        return self.actor.full_name if self.actor else "System"


def log_activity(actor, action, detail, link=None):
    """Queue an activity entry; the caller commits."""
    actor_id = getattr(actor, "id", actor)
    db.session.add(
        ActivityLog(
            actor_id=actor_id,
            action=action,
            detail=detail,
            link=link,
        )
    )
