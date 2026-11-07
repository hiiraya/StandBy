"""Persistent counters for permanent member-ID allocation."""

from app.extensions import db


class MemberIdSequence(db.Model):
    """One monotonic member-number counter for each graduation year."""

    __tablename__ = "member_id_sequence"

    graduation_year = db.Column(db.Integer, primary_key=True)
    last_sequence = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
