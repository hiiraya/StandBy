from app.extensions import db
from app.utils import utcnow


class Notification(db.Model):
    """An in-app message for one member (schedule published, swap, etc.)."""

    notification_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False, index=True
    )
    message = db.Column(db.String(255), nullable=False)
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship(
        "User",
        backref=db.backref("notifications", lazy=True, order_by="Notification.created_at.desc()"),
    )


def notify(user_id, message, link=None):
    """Queue a notification; the caller commits."""
    db.session.add(Notification(user_id=user_id, message=message, link=link))
