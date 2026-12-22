"""Events are queued while a change is made and published only after the commit succeeds. A client therefore never
hears about a change that was rolled back."""

import logging
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.realtime.bus import get_bus
from app.shared.time import utc_now

logger = logging.getLogger(__name__)

_KEY = "realtime_outbox"


def queue_event(session: AsyncSession, channel: str, event_type: str, data: dict[str, Any], at: datetime | None = None) -> None:
    session.info.setdefault(_KEY, []).append(
        (channel, {"type": event_type, "data": data, "at": (at or utc_now()).isoformat()})
    )


async def commit_and_publish(session: AsyncSession) -> None:
    await session.commit()
    pending: list[tuple[str, dict[str, Any]]] = session.info.pop(_KEY, [])
    bus = get_bus()
    for channel, event in pending:
        try:
            await bus.publish(channel, event)
        except Exception:  # noqa: BLE001  the change is committed; a missed live update is recovered by refetching
            logger.warning("Could not publish a real-time event of type %s.", event["type"], exc_info=True)
