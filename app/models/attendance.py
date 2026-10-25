from app.extensions import db
from app.utils import utcnow


class Attendance(db.Model):
    attendance_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False, index=True
    )
    checked_in_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    checked_out_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship(
        "User", backref=db.backref("attendance_records", lazy=True)
    )

    @property
    def is_on_board(self):
        return self.checked_out_at is None
