"""Restaurant dashboard figures. Read-only: every number is computed from stored orders and history.

Days are restaurant days in RESTAURANT_TIMEZONE (India), so an order placed at 1 a.m. counts for that day.
"""

import uuid
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.orders.constants import OrderStatus
from app.modules.orders.models import Order, OrderStatusHistory
from app.modules.orders.schemas import DailyPointOut, RestaurantSummaryOut, TopItemOut
from app.shared.clock import RESTAURANT_TIMEZONE

REVENUE_STATUSES = frozenset(
    {
        OrderStatus.PLACED.value,
        OrderStatus.CONFIRMED.value,
        OrderStatus.PREPARING.value,
        OrderStatus.READY_FOR_PICKUP.value,
        OrderStatus.PICKED_UP.value,
        OrderStatus.OUT_FOR_DELIVERY.value,
        OrderStatus.DELIVERED.value,
    }
)
OPEN_STATUSES = REVENUE_STATUSES - {OrderStatus.DELIVERED.value}
TOP_ITEMS = 5
ZERO = Decimal("0.00")


async def restaurant_summary(session: AsyncSession, restaurant_id: uuid.UUID, days: int, now: datetime) -> RestaurantSummaryOut:
    local_today = now.astimezone(RESTAURANT_TIMEZONE).date()
    first_day = local_today - timedelta(days=days - 1)
    start = datetime.combine(first_day, time.min, tzinfo=RESTAURANT_TIMEZONE)

    result = await session.execute(
        select(Order)
        .where(Order.restaurant_id == restaurant_id, Order.created_at >= start)
        .options(selectinload(Order.items))
        .execution_options(populate_existing=True)
    )
    orders = list(result.scalars().all())
    earning = [order for order in orders if order.status in REVENUE_STATUSES]

    revenue = sum((order.total for order in earning), ZERO)
    by_status = Counter(order.status for order in orders)

    return RestaurantSummaryOut(
        days=days,
        from_date=first_day,
        to_date=local_today,
        orders=len(orders),
        open_orders=sum(1 for order in orders if order.status in OPEN_STATUSES),
        revenue=revenue,
        average_acceptance_minutes=await _average_acceptance(session, orders),
        by_status=dict(sorted(by_status.items())),
        top_items=_top_items(earning),
        daily=_daily(orders, first_day, days, earning),
    )


async def _average_acceptance(session: AsyncSession, orders: list[Order]) -> Decimal | None:
    """Minutes from placement to the restaurant's acceptance, averaged over orders that were accepted."""
    placed = {order.id: order.placed_at for order in orders if order.placed_at is not None}
    if not placed:
        return None
    result = await session.execute(
        select(OrderStatusHistory.order_id, OrderStatusHistory.created_at).where(
            OrderStatusHistory.order_id.in_(list(placed)),
            OrderStatusHistory.to_status == OrderStatus.CONFIRMED.value,
        )
    )
    accepted_at: dict[uuid.UUID, datetime] = {}
    for order_id, at in result.all():
        accepted_at[order_id] = min(at, accepted_at.get(order_id, at))
    minutes = [
        (accepted_at[order_id] - placed_at).total_seconds() / 60
        for order_id, placed_at in placed.items()
        if order_id in accepted_at
    ]
    if not minutes:
        return None
    average = Decimal(str(sum(minutes) / len(minutes)))
    return average.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _top_items(earning: list[Order]) -> list[TopItemOut]:
    quantity: Counter[str] = Counter()
    revenue: dict[str, Decimal] = {}
    for order in earning:
        for item in order.items:
            quantity[item.name] += item.quantity
            revenue[item.name] = revenue.get(item.name, ZERO) + item.line_total
    ranked = sorted(quantity.items(), key=lambda pair: (-pair[1], pair[0]))[:TOP_ITEMS]
    return [TopItemOut(name=name, quantity=count, revenue=revenue[name]) for name, count in ranked]


def _daily(orders: list[Order], first_day: date, days: int, earning: list[Order]) -> list[DailyPointOut]:
    counts = {first_day + timedelta(days=offset): [0, ZERO] for offset in range(days)}
    for order in orders:
        bucket = counts.get(order.created_at.astimezone(RESTAURANT_TIMEZONE).date())
        if bucket is not None:
            bucket[0] += 1
    for order in earning:
        bucket = counts.get(order.created_at.astimezone(RESTAURANT_TIMEZONE).date())
        if bucket is not None:
            bucket[1] += order.total
    return [DailyPointOut(date=day, orders=count, revenue=amount) for day, (count, amount) in counts.items()]
