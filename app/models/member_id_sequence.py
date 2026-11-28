"""Persistent counters for permanent member-ID allocation."""

from app.extensions import db


class MemberIdSequence(db.Model):
    """One monotonic four-digit counter per graduation year and satellite."""

    __tablename__ = "member_id_sequence"

    graduation_year = db.Column(db.Integer, primary_key=True)
    satellite_code = db.Column(db.String(1), primary_key=True)
    last_sequence = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
