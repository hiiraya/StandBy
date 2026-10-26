"""SQLAlchemy models for the website.

Import model modules here so Flask-Migrate can discover their tables.
"""

from app.models.attendance import Attendance
from app.models.checklist import ChecklistItem, ChecklistReport
from app.models.equipment import Equipment
from app.models.schedule import ScheduleCue
from app.models.user import User

__all__ = [
    "Attendance",
    "ChecklistItem",
    "ChecklistReport",
    "Equipment",
    "ScheduleCue",
    "User",
]
