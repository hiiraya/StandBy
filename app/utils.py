from datetime import datetime, timezone


def utcnow():
    """Current UTC time as a naive datetime.

    Stored timestamps are naive UTC so they compare consistently after a
    round-trip through SQLite (which drops tzinfo).
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
