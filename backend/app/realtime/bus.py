"""Publish/subscribe for real-time events.

Two implementations share one interface. The in-process bus serves one process. The Redis bus lets several API
processes and workers exchange events, so a worker's update reaches a socket held by an API process.
Events are advisory: anything important is also stored (orders, notifications), so a client that misses an event
can refetch it.
"""

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any, Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)

QUEUE_LIMIT = 200
RESYNC_MESSAGE: dict[str, Any] = {"type": "resync", "data": {}}


class Subscription(Protocol):
    async def get(self) -> dict[str, Any]: ...

    async def close(self) -> None: ...


class EventBus(Protocol):
    async def publish(self, channel: str, message: dict[str, Any]) -> None: ...

    async def subscribe(self, channel: str) -> Subscription: ...

    async def close(self) -> None: ...


class MemorySubscription:
    def __init__(self, bus: "MemoryBus", channel: str) -> None:
        self._bus = bus
        self._channel = channel
        self._queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=QUEUE_LIMIT)

    def offer(self, message: dict[str, Any]) -> None:
        try:
            self._queue.put_nowait(message)
        except asyncio.QueueFull:
            # A slow reader cannot hold memory forever. Its backlog is replaced by one resync marker, and the
            # client refetches what it missed.
            while not self._queue.empty():
                self._queue.get_nowait()
            self._queue.put_nowait(RESYNC_MESSAGE)

    async def get(self) -> dict[str, Any]:
        return await self._queue.get()

    async def close(self) -> None:
        self._bus.remove(self._channel, self)


class MemoryBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[MemorySubscription]] = defaultdict(set)

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        for subscriber in list(self._subscribers.get(channel, ())):
            subscriber.offer(message)

    async def subscribe(self, channel: str) -> MemorySubscription:
        subscription = MemorySubscription(self, channel)
        self._subscribers[channel].add(subscription)
        return subscription

    def remove(self, channel: str, subscription: MemorySubscription) -> None:
        subscribers = self._subscribers.get(channel)
        if subscribers is not None:
            subscribers.discard(subscription)
            if not subscribers:
                del self._subscribers[channel]

    async def close(self) -> None:
        self._subscribers.clear()


class RedisSubscription:
    def __init__(self, pubsub: Any, channel: str) -> None:
        self._pubsub = pubsub
        self._channel = channel

    async def get(self) -> dict[str, Any]:
        while True:
            message = await self._pubsub.get_message(ignore_subscribe_messages=True, timeout=30)
            if message is not None:
                return json.loads(message["data"])

    async def close(self) -> None:
        await self._pubsub.unsubscribe(self._channel)
        await self._pubsub.aclose()


class RedisBus:
    def __init__(self, url: str) -> None:
        import redis.asyncio as redis

        self._redis = redis.from_url(url, decode_responses=True)

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        await self._redis.publish(channel, json.dumps(message, default=str))

    async def subscribe(self, channel: str) -> RedisSubscription:
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(channel)
        return RedisSubscription(pubsub, channel)

    async def close(self) -> None:
        await self._redis.aclose()


_bus: EventBus | None = None


def get_bus() -> EventBus:
    """The process-wide bus, chosen by REALTIME_BACKEND. Tests may replace it with set_bus."""
    global _bus
    if _bus is None:
        settings = get_settings()
        _bus = RedisBus(settings.redis_url) if settings.realtime_backend == "redis" else MemoryBus()
    return _bus


def set_bus(bus: EventBus | None) -> None:
    global _bus
    _bus = bus
