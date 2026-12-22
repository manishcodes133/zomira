"""The in-process event bus. No database."""

import asyncio

from app.realtime.bus import RESYNC_MESSAGE, MemoryBus, QUEUE_LIMIT


def run(coroutine):  # type: ignore[no-untyped-def]
    return asyncio.run(coroutine)


def test_subscribers_receive_only_their_channel() -> None:
    async def scenario() -> tuple[dict, bool]:  # type: ignore[type-arg]
        bus = MemoryBus()
        mine = await bus.subscribe("order:1")
        other = await bus.subscribe("order:2")
        await bus.publish("order:1", {"type": "order.status", "data": {"status": "confirmed"}})
        received = await asyncio.wait_for(mine.get(), 1)
        other_has_event = not other._queue.empty()  # noqa: SLF001
        await mine.close()
        await other.close()
        return received, other_has_event

    received, other_has_event = run(scenario())
    assert received["data"] == {"status": "confirmed"}
    assert other_has_event is False


def test_a_closed_subscription_stops_receiving_and_the_channel_is_forgotten() -> None:
    async def scenario() -> bool:
        bus = MemoryBus()
        subscription = await bus.subscribe("restaurant:1")
        await subscription.close()
        await bus.publish("restaurant:1", {"type": "order.status"})
        return "restaurant:1" in bus._subscribers  # noqa: SLF001

    assert run(scenario()) is False


def test_a_slow_reader_is_resynced_instead_of_growing_without_limit() -> None:
    async def scenario() -> list[dict]:  # type: ignore[type-arg]
        bus = MemoryBus()
        subscription = await bus.subscribe("user:1")
        for index in range(QUEUE_LIMIT + 5):
            await bus.publish("user:1", {"type": "notification", "data": {"n": index}})
        first = await asyncio.wait_for(subscription.get(), 1)
        leftover = subscription._queue.qsize()  # noqa: SLF001
        await subscription.close()
        return [first, {"leftover": leftover}]

    first, leftover = run(scenario())
    assert first == RESYNC_MESSAGE
    # The overflow replaced the backlog with one resync marker; events after it are still delivered.
    assert leftover["leftover"] == 4
