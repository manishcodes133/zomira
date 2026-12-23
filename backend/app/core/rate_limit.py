import logging
import time
from typing import Protocol

from app.core.config import get_settings
from app.core.exceptions import RateLimitedError

logger = logging.getLogger(__name__)

# Memory is pruned when it grows past this many keys, so a flood of distinct keys cannot exhaust it.
_MEMORY_PRUNE_THRESHOLD = 10_000


def _now() -> float:
    return time.time()


class RateLimitBackend(Protocol):
    async def hit(self, key: str, window_seconds: int) -> int:
        """Counts one attempt for key in the current fixed window and returns the count so far."""
        ...


class MemoryRateLimitBackend:
    """Counts inside this process. Each process keeps its own counts, so with several processes the real limit is higher."""

    def __init__(self) -> None:
        self._counts: dict[str, tuple[int, int]] = {}

    async def hit(self, key: str, window_seconds: int) -> int:
        bucket = int(_now() // window_seconds)
        previous_bucket, count = self._counts.get(key, (bucket, 0))
        count = count + 1 if previous_bucket == bucket else 1
        self._counts[key] = (bucket, count)
        if len(self._counts) > _MEMORY_PRUNE_THRESHOLD:
            self._counts = {k: v for k, v in self._counts.items() if v[0] == bucket}
        return count


class RedisRateLimitBackend:
    """Counts in Redis, so every API process shares the same limits. Used when REALTIME_BACKEND=redis."""

    def __init__(self, url: str) -> None:
        import redis.asyncio as redis

        self._client = redis.from_url(url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)

    async def hit(self, key: str, window_seconds: int) -> int:
        bucket = int(_now() // window_seconds)
        redis_key = f"ratelimit:{key}:{bucket}"
        count = await self._client.incr(redis_key)
        if count == 1:
            # Keep the counter a little past its window so a late check still sees it.
            await self._client.expire(redis_key, window_seconds * 2)
        return int(count)


_backend: RateLimitBackend | None = None


def _get_backend() -> RateLimitBackend:
    global _backend
    if _backend is None:
        settings = get_settings()
        if settings.realtime_backend == "redis":
            _backend = RedisRateLimitBackend(settings.redis_url)
        else:
            _backend = MemoryRateLimitBackend()
    return _backend


def reset_rate_limits() -> None:
    """Forgets all counts. Tests call this so one test's attempts do not affect the next."""
    global _backend
    _backend = None


async def enforce_rate_limit(key: str, limit: int, window_seconds: int) -> None:
    """Raises RateLimitedError (429) once a key has used its attempts in the current window.

    If the counter store is unavailable the request is allowed and the failure is logged. Availability is kept,
    and the per-account lockout still applies. The readiness probe reports Redis failures.
    """
    try:
        count = await _get_backend().hit(key, window_seconds)
    except Exception:
        logger.exception("Rate limit store is unavailable; allowing the request")
        return

    if count > limit:
        seconds_left = window_seconds - int(_now() % window_seconds)
        raise RateLimitedError(retry_after=max(seconds_left, 1))
