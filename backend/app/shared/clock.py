from datetime import datetime, time
from zoneinfo import ZoneInfo

from fastapi import Depends

from app.shared.time import utc_now

# Restaurants and customers are in India. "Open now" and weekday rules use this zone, not the server's.
RESTAURANT_TIMEZONE = ZoneInfo("Asia/Kolkata")


def local_now() -> datetime:
    """Current time in the restaurant timezone. Tests replace the dependency below to fix the time."""
    return utc_now().astimezone(RESTAURANT_TIMEZONE)


def get_now() -> datetime:
    return local_now()


# Routes that depend on the time take it from here, so they can be tested at a fixed moment.
Now = Depends(get_now)


def is_within_hours(day_of_week: int, is_closed: bool, opens_at: time | None, closes_at: time | None, at: datetime) -> bool:
    """True when the moment falls inside one day's opening window. Overnight windows are not supported."""
    if is_closed or opens_at is None or closes_at is None:
        return False
    if at.weekday() != day_of_week:
        return False
    current = at.time().replace(tzinfo=None)
    return opens_at <= current < closes_at
