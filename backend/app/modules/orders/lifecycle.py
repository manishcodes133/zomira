"""Applies a validated status change to an order and keeps stock, coupons and history consistent with it.

Callers must hold the order's row lock (OrderRepository.lock) and commit afterwards.
"""

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.orders.constants import (
    RELEASES_STOCK_ON,
    Actor,
    OrderStatus,
    PaymentAttemptStatus,
    PaymentStatus,
)
from app.modules.orders.errors import OrderTransitionError
from app.modules.orders.models import Order
from app.modules.orders.repository import history_row, release_coupon, restock
from app.modules.notifications.service import record_order_change
from app.modules.orders.state_machine import InvalidTransitionError, check_transition


async def transition(
    session: AsyncSession,
    order: Order,
    target: OrderStatus,
    *,
    actor: Actor,
    now: datetime,
    actor_user_id: uuid.UUID | None = None,
    note: str | None = None,
) -> None:
    current = OrderStatus(order.status)
    try:
        check_transition(current, target, actor)
    except InvalidTransitionError as exc:
        raise OrderTransitionError(f"This order cannot be moved from {current.value} to {target.value}.") from exc

    order.status = target.value
    session.add(history_row(order, current.value, target.value, actor.value, actor_user_id, note, now))
    await record_order_change(
        session,
        order_id=order.id,
        order_number=order.order_number,
        customer_id=order.user_id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        status=target.value,
        item_count=len(order.items),
        now=now,
    )
    if target == OrderStatus.PLACED and order.placed_at is None:
        order.placed_at = now
    if target == OrderStatus.PLACED:
        order.pending_expires_at = None

    if target in RELEASES_STOCK_ON and not order.stock_released:
        await _release(session, order)


async def _release(session: AsyncSession, order: Order) -> None:
    """Returns the reserved dishes and coupon redemption. Runs once per order (guarded by stock_released)."""
    await restock(session, list(order.items))
    if order.coupon_id is not None:
        await release_coupon(session, order.coupon_id)
    order.stock_released = True


async def expire_unpaid(session: AsyncSession, order: Order, *, now: datetime) -> None:
    """Closes an order whose payment window has passed. Open payment attempts are marked failed."""
    await transition(
        session,
        order,
        OrderStatus.PAYMENT_FAILED,
        actor=Actor.SYSTEM,
        now=now,
        note="The payment was not completed in time.",
    )
    order.payment_status = PaymentStatus.NOT_PAID.value
    for attempt in order.payments:
        if attempt.status == PaymentAttemptStatus.CREATED.value:
            attempt.status = PaymentAttemptStatus.FAILED.value
            attempt.failure_reason = "Payment window closed."
