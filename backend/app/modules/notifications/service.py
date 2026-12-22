"""Creates notifications and their live copies, and records what each order change means for each party.

Everything here adds rows and queues events in the caller's session. The caller commits with commit_and_publish.
"""

import uuid
from datetime import datetime

from sqlalchemy import func, select, union, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.notifications.models import Notification
from app.modules.restaurant_staff.models import RestaurantStaff
from app.modules.restaurants.models import Restaurant
from app.realtime.outbox import queue_event
from app.realtime.topics import order_channel, restaurant_channel, user_channel

LIST_LIMIT = 50

# Customer messages per order status: (title, body, email the customer as well).
CUSTOMER_MESSAGES: dict[str, tuple[str, str, bool]] = {
    "placed": ("Order placed", "We've received order {order_number}.", False),
    "confirmed": ("Order accepted", "{restaurant} accepted order {order_number}.", False),
    "preparing": ("Being prepared", "{restaurant} is preparing order {order_number}.", False),
    "ready_for_pickup": ("Ready for pickup", "Order {order_number} is ready and waiting for a delivery partner.", False),
    "picked_up": ("Picked up", "Order {order_number} is with the delivery partner.", False),
    "out_for_delivery": ("On the way", "Order {order_number} is on its way to you.", False),
    "delivered": ("Delivered", "Order {order_number} was delivered. Enjoy your meal.", True),
    "rejected": ("Order not accepted", "{restaurant} could not accept order {order_number}.", True),
    "cancelled": ("Order cancelled", "Order {order_number} was cancelled.", True),
    "refunded": ("Refund processed", "Your refund for order {order_number} has been processed.", True),
}


def notify(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    kind: str,
    title: str,
    body: str,
    now: datetime,
    data: dict | None = None,  # type: ignore[type-arg]
    email: bool = False,
) -> Notification:
    row = Notification(
        id=uuid.uuid4(),
        user_id=user_id,
        kind=kind,
        title=title,
        body=body,
        data=data or {},
        created_at=now,
        email_requested=email,
    )
    session.add(row)
    queue_event(
        session,
        user_channel(user_id),
        "notification",
        {"id": str(row.id), "kind": kind, "title": title, "body": body, "data": data or {}},
        now,
    )
    return row


async def restaurant_member_ids(session: AsyncSession, restaurant_id: uuid.UUID) -> list[uuid.UUID]:
    owner = select(Restaurant.owner_user_id).where(Restaurant.id == restaurant_id)
    staff = select(RestaurantStaff.user_id).where(RestaurantStaff.restaurant_id == restaurant_id)
    result = await session.execute(union(owner, staff))
    return list(result.scalars().all())


async def record_order_change(
    session: AsyncSession,
    *,
    order_id: uuid.UUID,
    order_number: str,
    customer_id: uuid.UUID,
    restaurant_id: uuid.UUID,
    restaurant_name: str,
    status: str,
    item_count: int,
    now: datetime,
) -> None:
    """Tells the order's topics about a status change, and tells each party what it means for them."""
    payload = {"order_id": str(order_id), "status": status}
    queue_event(session, order_channel(order_id), "order.status", payload, now)
    queue_event(session, restaurant_channel(restaurant_id), "order.status", {**payload, "order_number": order_number}, now)

    if status == "placed":
        # The restaurant hears about a new order, whichever payment method was used.
        for member in await restaurant_member_ids(session, restaurant_id):
            notify(
                session,
                user_id=member,
                kind="restaurant.order_placed",
                title="New order",
                body=f"Order {order_number} · {item_count} item{'s' if item_count != 1 else ''}.",
                now=now,
                data={"order_id": str(order_id), "restaurant_id": str(restaurant_id)},
            )

    message = CUSTOMER_MESSAGES.get(status)
    if message is not None:
        title, body, email = message
        notify(
            session,
            user_id=customer_id,
            kind=f"order.{status}",
            title=title,
            body=body.format(order_number=order_number, restaurant=restaurant_name),
            now=now,
            data={"order_id": str(order_id), "order_number": order_number},
            email=email,
        )


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_user(self, user_id: uuid.UUID, limit: int) -> tuple[list[Notification], int]:
        result = await self._session.execute(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(min(limit, LIST_LIMIT))
        )
        unread = await self._session.execute(
            select(func.count()).select_from(Notification).where(
                Notification.user_id == user_id, Notification.read_at.is_(None)
            )
        )
        return list(result.scalars().all()), unread.scalar_one()

    async def mark_read(self, user_id: uuid.UUID, notification_id: uuid.UUID, now: datetime) -> Notification:
        row = await self._session.get(Notification, notification_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Notification not found.")
        if row.read_at is None:
            row.read_at = now
        return row

    async def mark_all_read(self, user_id: uuid.UUID, now: datetime) -> int:
        result = await self._session.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
            .values(read_at=now)
        )
        return result.rowcount or 0
