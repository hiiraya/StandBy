from app.extensions import db


class ChecklistItem(db.Model):
    checklist_item_id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(150), nullable=False)
    is_done = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    completed_by_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )

    completed_by = db.relationship("User", foreign_keys=[completed_by_id])
