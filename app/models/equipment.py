from app.extensions import db


class Equipment(db.Model):
    equipment_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), default="")
    quantity = db.Column(db.Integer, default=0)
    status = db.Column(db.String(50), default="In Storage")
