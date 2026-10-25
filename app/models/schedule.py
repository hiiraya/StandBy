from app.extensions import db


class ScheduleCue(db.Model):
    cue_id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    notes = db.Column(db.String(255), default="")
