from datetime import datetime, time

from app.modules.discovery.repository import escape_like
from app.shared.clock import RESTAURANT_TIMEZONE, is_within_hours

# These tests need no database: they cover the pure rules behind "open now" and search.
MONDAY = 0
TUESDAY = 1


def at(hour: int, minute: int = 0, weekday_date: int = 21) -> datetime:
    """Dec 21 2026 is a Monday; Dec 22 is a Tuesday."""
    return datetime(2026, 12, weekday_date, hour, minute, tzinfo=RESTAURANT_TIMEZONE)


def test_opening_time_is_inclusive() -> None:
    assert is_within_hours(MONDAY, False, time(11, 0), time(22, 0), at(11, 0))


def test_closing_time_is_exclusive() -> None:
    assert not is_within_hours(MONDAY, False, time(11, 0), time(22, 0), at(22, 0))
    assert is_within_hours(MONDAY, False, time(11, 0), time(22, 0), at(21, 59))


def test_before_opening_is_closed() -> None:
    assert not is_within_hours(MONDAY, False, time(11, 0), time(22, 0), at(10, 59))


def test_other_weekday_does_not_match() -> None:
    assert not is_within_hours(TUESDAY, False, time(11, 0), time(22, 0), at(13, 0, weekday_date=21))


def test_closed_day_never_matches() -> None:
    assert not is_within_hours(MONDAY, True, time(11, 0), time(22, 0), at(13, 0))


def test_missing_times_never_match() -> None:
    assert not is_within_hours(MONDAY, False, None, time(22, 0), at(13, 0))
    assert not is_within_hours(MONDAY, False, time(11, 0), None, at(13, 0))


def test_escape_like_neutralises_wildcards() -> None:
    assert escape_like("100%") == "100\\%"
    assert escape_like("a_b") == "a\\_b"
    assert escape_like("back\\slash") == "back\\\\slash"
    assert escape_like("plain") == "plain"
