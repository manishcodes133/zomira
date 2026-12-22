"""Background work: closes unpaid orders, moves on stale delivery offers, and sends queued emails.

Each job runs in its own transaction under a transaction-scoped advisory lock. Two workers running at once skip a
job the other is already doing, and the lock is released by the commit, so a crashed worker never holds it.
"""

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session_factory
from app.integrations.email.base import EmailMessage
from app.integrations.email.registry import get_email_sender
from app.modules.delivery.dispatch import sweep_expired_offers
from app.modules.notifications.models import MAX_EMAIL_ATTEMPTS, Notification
from app.modules.orders.constants import OrderStatus
from app.modules.orders.lifecycle import expire_unpaid
from app.modules.orders.repository import OrderRepository
from app.modules.users.models import User
from app.realtime.outbox import commit_and_publish
from app.shared.time import utc_now

logger = logging.getLogger(__name__)

BATCH = 50


async def expire_orders(session: AsyncSession, now: datetime) -> int:
    closed = 0
    for order_id in await OrderRepository(session).due_pending_ids(now, BATCH):
        order = await OrderRepository(session).lock(order_id)
        if order is not None and order.status == OrderStatus.PENDING_PAYMENT.value and order.pending_expires_at and order.pending_expires_at <= now:
            await expire_unpaid(session, order, now=now)
            closed += 1
    return closed


async def move_stale_offers(session: AsyncSession, now: datetime) -> int:
    await sweep_expired_offers(session, now)
    return 0  # the sweep reports nothing; its effects are visible in the data and in the events it sends


async def send_emails(session: AsyncSession, now: datetime) -> int:
    rows = await session.execute(
        select(Notification, User.email)
        .join(User, User.id == Notification.user_id)
        .where(
            Notification.email_requested.is_(True),
            Notification.email_sent_at.is_(None),
            Notification.email_attempts < MAX_EMAIL_ATTEMPTS,
        )
        .order_by(Notification.created_at)
        .limit(BATCH)
        .with_for_update(of=Notification, skip_locked=True)
    )
    sender = get_email_sender()
    sent = 0
    for notification, address in rows.all():
        try:
            await sender.send(EmailMessage(to=address, subject=notification.title, body=f"{notification.body}\n\n— ZOMIRA"))
            notification.email_sent_at = now
            sent += 1
        except Exception:  # noqa: BLE001  retried on the next run until MAX_EMAIL_ATTEMPTS
            notification.email_attempts += 1
            logger.warning("Email for notification %s failed (attempt %d).", notification.id, notification.email_attempts, exc_info=True)
    return sent


JOBS: dict[str, Callable[[AsyncSession, datetime], Awaitable[int]]] = {
    "expire_orders": expire_orders,
    "move_stale_offers": move_stale_offers,
    "send_emails": send_emails,
}


async def _run_job(name: str, job: Callable[[AsyncSession, datetime], Awaitable[int]], now: datetime) -> int:
    async with get_session_factory()() as session:
        locked = (
            await session.execute(text("SELECT pg_try_advisory_xact_lock(hashtext(:key))"), {"key": f"zomira-job:{name}"})
        ).scalar()
        if not locked:
            return 0  # another worker is running this job
        done = await job(session, now)
        await commit_and_publish(session)
        return done


async def run_once(now: datetime | None = None) -> dict[str, int]:
    """Runs every job once. A failing job is logged and does not stop the others."""
    moment = now or utc_now()
    report: dict[str, int] = {}
    for name, job in JOBS.items():
        try:
            report[name] = await _run_job(name, job, moment)
        except Exception:  # noqa: BLE001
            logger.exception("Background job %s failed.", name)
            report[name] = -1
    return report
