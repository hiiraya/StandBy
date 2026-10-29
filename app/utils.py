"""Time helpers.

Timestamps are stored as naive UTC — that keeps comparisons and ordering
stable in SQLite, which drops tzinfo. Anything a person reads, and anything
that decides what "today" means, is in Philippine time (PHT, UTC+8, no DST).
"""

from datetime import datetime, timedelta, timezone

PHT = timezone(timedelta(hours=8), "PHT")

#: How stored timestamps are shown in the UI.
DISPLAY_FORMAT = "%b %d, %Y %I:%M %p"


def utcnow():
    """Current UTC time as a naive datetime (the value that gets stored)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def now_pht():
    """Current Philippine time as a naive datetime, for wall-clock comparisons.

    Schedule times are entered by hand in local time, so they compare against
    this rather than against UTC.
    """
    return datetime.now(PHT).replace(tzinfo=None)


def today_pht():
    """Today's date in the Philippines."""
    return datetime.now(PHT).date()


def to_pht(value):
    """Read a stored naive-UTC datetime and convert it to PHT (aware)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(PHT)


def format_pht(value, fmt=DISPLAY_FORMAT):
    """Format a stored UTC datetime for display, e.g. ``Nov 04, 2026 08:30 AM``."""
    converted = to_pht(value)
    return converted.strftime(fmt) if converted else ""


def time_ago(value):
    """Short relative label for a stored UTC timestamp, e.g. ``12 min ago``."""
    moment = to_pht(value)
    if moment is None:
        return ""
    seconds = int((datetime.now(PHT) - moment).total_seconds())
    if seconds < 0:
        seconds = 0
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} hr ago" if hours > 1 else "1 hr ago"
    days = hours // 24
    if days == 1:
        return "yesterday"
    if days < 7:
        return f"{days} days ago"
    return moment.strftime("%b %d")
