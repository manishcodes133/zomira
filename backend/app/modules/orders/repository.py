import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError
from app.modules.coupons.errors import CouponInvalidError
from app.modules.coupons.models import Coupon
from app.modules.inventory.models import InventoryLevel
from app.modules.orders.models import Order, OrderItem, OrderStatusHistory, Payment, Refund
from app.modules.orders.constants import OrderStatus, PaymentAttemptStatus

LIST_LIMIT_MAX = 50


def _detail_options(query):  # type: ignore[no-untyped-def]
    return query.options(
        selectinload(Order.items),
        selectinload(Order.history),
        selectinload(Order.payments),
        selectinload(Order.refunds),
    ).execution_options(populate_existing=True)


class OrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_request(self, user_id: uuid.UUID, client_request_id: str) -> Order | None:
        result = await self._session.execute(
            _detail_options(select(Order).where(Order.user_id == user_id, Order.client_request_id == client_request_id))
        )
        return result.scalar_one_or_none()

    async def get_for_user(self, user_id: uuid.UUID, order_id: uuid.UUID) -> Order | None:
        result = await self._session.execute(
            _detail_options(select(Order).where(Order.id == order_id, Order.user_id == user_id))
        )
        return result.scalar_one_or_none()

    async def get_for_restaurant(self, restaurant_id: uuid.UUID, order_id: uuid.UUID) -> Order | None:
        result = await self._session.execute(
            _detail_options(select(Order).where(Order.id == order_id, Order.restaurant_id == restaurant_id))
        )
        return result.scalar_one_or_none()

    async def lock(self, order_id: uuid.UUID) -> Order | None:
        """Row lock on one order. Every status change and payment event takes it first, so they run one at a time."""
        result = await self._session.execute(
            _detail_options(select(Order).where(Order.id == order_id)).with_for_update(of=Order)
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: uuid.UUID, limit: int) -> list[Order]:
        result = await self._session.execute(
            select(Order)
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
            .limit(min(limit, LIST_LIMIT_MAX))
            .options(selectinload(Order.items))
        )
        return list(result.scalars().all())

    async def list_for_restaurant(self, restaurant_id: uuid.UUID, statuses: list[str], limit: int) -> list[Order]:
        query = select(Order).where(Order.restaurant_id == restaurant_id)
        if statuses:
            query = query.where(Order.status.in_(statuses))
        result = await self._session.execute(
            query.order_by(Order.created_at.desc()).limit(min(limit, LIST_LIMIT_MAX)).options(selectinload(Order.items))
        )
        return list(result.scalars().all())

    async def due_pending_ids(self, now: datetime, limit: int, user_id: uuid.UUID | None = None) -> list[uuid.UUID]:
        query = select(Order.id).where(
            Order.status == OrderStatus.PENDING_PAYMENT.value, Order.pending_expires_at <= now
        )
        if user_id is not None:
            query = query.where(Order.user_id == user_id)
        result = await self._session.execute(query.order_by(Order.pending_expires_at).limit(limit))
        return list(result.scalars().all())

    async def order_number_taken(self, number: str) -> bool:
        result = await self._session.execute(select(Order.id).where(Order.order_number == number))
        return result.scalar_one_or_none() is not None

    async def payment_by_provider_order(self, order_id: uuid.UUID, provider_order_id: str) -> Payment | None:
        result = await self._session.execute(
            select(Payment).where(Payment.order_id == order_id, Payment.provider_order_id == provider_order_id)
        )
        return result.scalar_one_or_none()

    async def payment_by_provider_payment(self, provider_payment_id: str) -> Payment | None:
        result = await self._session.execute(select(Payment).where(Payment.provider_payment_id == provider_payment_id))
        return result.scalar_one_or_none()

    async def refund_by_provider_id(self, provider_refund_id: str) -> Refund | None:
        result = await self._session.execute(select(Refund).where(Refund.provider_refund_id == provider_refund_id))
        return result.scalar_one_or_none()

    async def open_attempts(self, order_id: uuid.UUID) -> list[Payment]:
        result = await self._session.execute(
            select(Payment).where(
                Payment.order_id == order_id,
                Payment.status == PaymentAttemptStatus.CREATED.value,
            )
        )
        return list(result.scalars().all())

    async def paid_attempt(self, order_id: uuid.UUID) -> Payment | None:
        result = await self._session.execute(
            select(Payment)
            .where(Payment.order_id == order_id, Payment.status == PaymentAttemptStatus.PAID.value)
            .order_by(Payment.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    def add(self, obj: object) -> None:
        self._session.add(obj)


async def reserve_stock(session: AsyncSession, quantities: dict[uuid.UUID, tuple[str, int]]) -> None:
    """Takes stock for each dish, locking the inventory rows in id order so concurrent orders cannot deadlock.
    Untracked dishes (no quantity) are never limited."""
    for item_id in sorted(quantities):
        name, needed = quantities[item_id]
        result = await session.execute(
            select(InventoryLevel).where(InventoryLevel.menu_item_id == item_id).with_for_update()
        )
        level = result.scalar_one_or_none()
        if level is None or level.quantity is None:
            continue
        if level.quantity < needed:
            raise ConflictError(
                f"Only {level.quantity} of {name} left. Update your cart and try again.",
                code="item_unavailable",
            )
        level.quantity -= needed


async def restock(session: AsyncSession, items: list[OrderItem]) -> None:
    """Gives back what an order reserved. Dishes that were untracked or removed from the menu are skipped."""
    totals: dict[uuid.UUID, int] = {}
    for item in items:
        if item.menu_item_id is not None:
            totals[item.menu_item_id] = totals.get(item.menu_item_id, 0) + item.quantity
    for item_id in sorted(totals):
        await session.execute(
            update(InventoryLevel)
            .where(InventoryLevel.menu_item_id == item_id, InventoryLevel.quantity.is_not(None))
            .values(quantity=InventoryLevel.quantity + totals[item_id])
        )


async def reserve_coupon(session: AsyncSession, coupon_id: uuid.UUID) -> None:
    """Counts one redemption if the coupon still has room. The conditional update is atomic under concurrency."""
    result = await session.execute(
        update(Coupon)
        .where(
            Coupon.id == coupon_id,
            Coupon.is_active.is_(True),
            (Coupon.usage_limit.is_(None)) | (Coupon.redemption_count < Coupon.usage_limit),
        )
        .values(redemption_count=Coupon.redemption_count + 1)
        .returning(Coupon.id)
    )
    if result.scalar_one_or_none() is None:
        raise CouponInvalidError("exhausted", "This coupon has been fully used.")


async def release_coupon(session: AsyncSession, coupon_id: uuid.UUID) -> None:
    await session.execute(
        update(Coupon)
        .where(Coupon.id == coupon_id, Coupon.redemption_count > 0)
        .values(redemption_count=Coupon.redemption_count - 1)
    )


def history_row(order: Order, from_status: str | None, to_status: str, actor: str, actor_user_id: uuid.UUID | None, note: str | None, now: datetime) -> OrderStatusHistory:
    return OrderStatusHistory(
        order_id=order.id,
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        actor_user_id=actor_user_id,
        note=note,
        created_at=now,
    )


def attempt_is_open(payment: Payment) -> bool:
    return payment.status == PaymentAttemptStatus.CREATED.value
