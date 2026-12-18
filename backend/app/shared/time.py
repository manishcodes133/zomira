from datetime import UTC, datetime


def utc_now() -> datetime:
    """Timezone-aware current time in UTC. Use this everywhere instead of datetime.now()."""
    return datetime.now(UTC)
