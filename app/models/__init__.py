"""SQLAlchemy models for the website.

Import model modules here so Flask-Migrate can discover their tables.
"""

from app.models.activity import ActivityLog, log_activity
from app.models.attendance import Attendance
from app.models.checklist import ChecklistItem, ChecklistReport
from app.models.equipment import Equipment
from app.models.incident import IncidentReport
from app.models.member_id_sequence import MemberIdSequence
from app.models.notification import Notification, notify
from app.models.schedule import ScheduleAssignment, ScheduleEvent
from app.models.user import User

__all__ = [
    "ActivityLog",
    "Attendance",
    "ChecklistItem",
    "ChecklistReport",
    "Equipment",
    "IncidentReport",
    "MemberIdSequence",
    "Notification",
    "ScheduleAssignment",
    "ScheduleEvent",
    "User",
    "log_activity",
    "notify",
]
