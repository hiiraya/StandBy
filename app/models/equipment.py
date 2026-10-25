from app.extensions import db


class Equipment(db.Model):
    IN_STORAGE = "In Storage"
    CHECKED_OUT = "Checked Out"
    MAINTENANCE = "Maintenance"
    MISSING = "Missing"

    # Statuses that count as "needs attention" on the overview dashboard.
    ISSUE_STATUSES = (MAINTENANCE, MISSING)

    equipment_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), default="")
    quantity = db.Column(db.Integer, default=0)
    status = db.Column(db.String(50), default=IN_STORAGE)
