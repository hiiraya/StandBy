from flask_login import UserMixin

from app.constants import LOCATIONS
from app.extensions import db, login_manager

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.String(20), unique=True, nullable=False, index=True)
    firstname = db.Column(db.String(50), nullable=False)
    lastname = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    # Which satellite the member serves at.
    location = db.Column(db.String(40), nullable=False, default=LOCATIONS[0])
    birthday = db.Column(db.Date, nullable=True)
    phone_number = db.Column(db.String(30), nullable=True)

    # Profile picture, stored as a file name under instance/uploads/avatars/.
    avatar_filename = db.Column(db.String(255))
    # True for accounts an admin set up with a temporary password: the member is
    # sent to the password page before they can use the rest of the site.
    must_change_password = db.Column(db.Boolean, nullable=False, default=False)

    @property
    def full_name(self):
        return f"{self.firstname} {self.lastname}".strip()

    @property
    def initials(self):
        """Two letters for the fallback avatar, e.g. 'NR'."""
        letters = [part[0] for part in (self.firstname, self.lastname) if part]
        return "".join(letters[:2]).upper() or "?"

    @property
    def has_avatar(self):
        return bool(self.avatar_filename)

    @property
    def role_label(self):
        return "Administrator" if self.is_admin else "Crew"

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))
