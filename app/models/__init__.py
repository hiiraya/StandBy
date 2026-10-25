"""SQLAlchemy models for the website.

Import model modules here so Flask-Migrate can discover their tables.
"""

from app.models.equipment import Equipment
from app.models.user import User

__all__ = ["Equipment", "User"]
