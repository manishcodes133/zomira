"""Platform administration. Every write is audited in the same transaction as the change it records.

Authorization is by permission code on each route (see router.py). Nothing here trusts the caller's role labels.
"""

import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import Numeric, and_, delete, func, literal, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.admin.models import AuditLog
from app.modules.admin.service import record_audit
from app.modules.auth.models import Role, RefreshToken
from app.modules.coupons.models import Coupon
from app.modules.delivery.constants import OPEN_DELIVERY_STATUSES, PartnerStatus
from app.modules.delivery.models import Delivery, DeliveryPartner
from app.modules.orders.constants import PaymentAttemptStatus
from app.modules.orders.analytics import OPEN_STATUSES, REVENUE_STATUSES
from app.modules.orders.constants import RefundStatus
from app.modules.orders.models import Order, Payment, Refund
from app.modules.platform.models import PlatformSetting, RestaurantCommission
from app.modules.platform.schemas import (
    CouponIn,
    CouponPatchIn,
    DashboardOut,
    DayPointOut,
    TopRestaurantOut,
)
from app.modules.platform.settings import DEFAULT_COMMISSION_FALLBACK, DEFAULT_COMMISSION_KEY
from app.modules.restaurants.constants import RestaurantStatus
from app.modules.restaurants.models import Restaurant
from app.modules.users.models import User, user_roles
from app.shared.clock import RESTAURANT_TIMEZONE

TIMEZONE_NAME = "Asia/Kolkata"
TOP_LIMIT = 5


async def default_commission(session: AsyncSession) -> Decimal:
    row = await session.get(PlatformSetting, DEFAULT_COMMISSION_KEY)
    if row is None:
        return DEFAULT_COMMISSION_FALLBACK
    return Decimal(str(row.value.get("percent", DEFAULT_COMMISSION_FALLBACK)))


async def _count(session: AsyncSession, query) -> int:  # type: ignore[no-untyped-def]
    return int((await session.execute(select(func.count()).select_from(query.subquery()))).scalar_one())


class DashboardService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def summary(self, days: int, now: datetime) -> DashboardOut:
        s = self._session
        local_today = now.astimezone(RESTAURANT_TIMEZONE).date()
        first_day = local_today - timedelta(days=days - 1)
        start = datetime.combine(first_day, time.min, tzinfo=RESTAURANT_TIMEZONE)
        rate = await default_commission(s)

        customers = await s.execute(
            select(func.count(func.distinct(user_roles.c.user_id)))
            .select_from(user_roles)
            .join(Role, Role.id == user_roles.c.role_id)
            .where(Role.name == "customer")
        )
        day = func.date(func.timezone(TIMEZONE_NAME, Order.created_at))
        commission = func.sum(Order.taxable_amount * func.coalesce(RestaurantCommission.percent, literal(rate, Numeric(5, 2))) / 100)
        window = and_(Order.created_at >= start, Order.status.in_(REVENUE_STATUSES))

        daily_rows = (
            await s.execute(
                select(day, func.count(Order.id), func.sum(Order.total), commission)
                .select_from(Order)
                .outerjoin(RestaurantCommission, RestaurantCommission.restaurant_id == Order.restaurant_id)
                .where(window)
                .group_by(day)
            )
        ).all()
        by_day = {row[0]: row for row in daily_rows}
        daily = []
        for offset in range(days):
            current = first_day + timedelta(days=offset)
            row = by_day.get(current)
            daily.append(
                DayPointOut(
                    date=current,
                    orders=int(row[1]) if row else 0,
                    revenue=_money(row[2]) if row else Decimal("0.00"),
                    commission=_money(row[3]) if row else Decimal("0.00"),
                )
            )

        top_rows = (
            await s.execute(
                select(Order.restaurant_id, Order.restaurant_name, func.count(Order.id), func.sum(Order.total), commission)
                .select_from(Order)
                .outerjoin(RestaurantCommission, RestaurantCommission.restaurant_id == Order.restaurant_id)
                .where(window)
                .group_by(Order.restaurant_id, Order.restaurant_name)
                .order_by(func.sum(Order.total).desc())
                .limit(TOP_LIMIT)
            )
        ).all()

        return DashboardOut(
            days=days,
            customers=int(customers.scalar_one()),
            approved_restaurants=await _count(s, select(Restaurant.id).where(Restaurant.status == RestaurantStatus.APPROVED.value)),
            pending_restaurant_reviews=await _count(
                s, select(Restaurant.id).where(Restaurant.status == RestaurantStatus.PENDING_APPROVAL.value)
            ),
            approved_delivery_partners=await _count(
                s, select(DeliveryPartner.id).where(DeliveryPartner.status == PartnerStatus.APPROVED.value)
            ),
            pending_delivery_applications=await _count(
                s, select(DeliveryPartner.id).where(DeliveryPartner.status == PartnerStatus.PENDING_REVIEW.value)
            ),
            orders=sum(point.orders for point in daily),
            revenue=sum((point.revenue for point in daily), Decimal("0.00")),
            commission=sum((point.commission for point in daily), Decimal("0.00")),
            open_orders=await _count(s, select(Order.id).where(Order.status.in_(OPEN_STATUSES))),
            open_deliveries=await _count(s, select(Delivery.id).where(Delivery.status.in_(OPEN_DELIVERY_STATUSES))),
            failed_payments=await _count(
                s,
                select(Payment.id).where(
                    Payment.status == PaymentAttemptStatus.FAILED.value, Payment.created_at >= start
                ),
            ),
            pending_refunds=await _count(s, select(Refund.id).where(Refund.status == RefundStatus.PENDING.value)),
            daily=daily,
            top_restaurants=[
                TopRestaurantOut(
                    restaurant_id=row[0], name=row[1], orders=int(row[2]), revenue=_money(row[3]), commission=_money(row[4])
                )
                for row in top_rows
            ],
        )


def _money(value: Decimal | None) -> Decimal:
    return Decimal(value or 0).quantize(Decimal("0.01"))


class UserAdminService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(self, *, query: str | None, role: str | None, limit: int, offset: int) -> tuple[list[User], int]:
        filters = []
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
        if role:
            filters.append(User.roles.any(Role.name == role))
        base = select(User).where(*filters)
        total = await _count(self._session, base)
        result = await self._session.execute(
            base.options(selectinload(User.roles)).order_by(User.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all()), total

    async def _load(self, user_id: uuid.UUID) -> User:
        result = await self._session.execute(select(User).where(User.id == user_id).options(selectinload(User.roles)))
        user = result.scalar_one_or_none()
        if user is None:
            raise NotFoundError("User not found.")
        return user

    async def suspend(self, admin: User, user_id: uuid.UUID, reason: str, now: datetime) -> User:
        user = await self._load(user_id)
        if user.id == admin.id:
            raise ConflictError("You cannot suspend your own account.", code="cannot_suspend_self")
        if any(role.name == "super_admin" for role in user.roles):
            raise ConflictError("Platform administrators cannot be suspended here.", code="cannot_suspend_admin")
        user.is_active = False
        # Access tokens are re-checked on every request, so suspension takes effect at once. Refresh tokens are
        # revoked too, so the account cannot silently sign back in when access expires.
        await self._session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        record_audit(self._session, admin.id, "user.suspend", "user", user.id, {"reason": reason})
        return user

    async def reactivate(self, admin: User, user_id: uuid.UUID) -> User:
        user = await self._load(user_id)
        user.is_active = True
        record_audit(self._session, admin.id, "user.reactivate", "user", user.id)
        return user


class CouponAdminService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(self, *, active: bool | None, limit: int, offset: int) -> tuple[list[Coupon], int]:
        base = select(Coupon)
        if active is not None:
            base = base.where(Coupon.is_active.is_(active))
        total = await _count(self._session, base)
        result = await self._session.execute(base.order_by(Coupon.created_at.desc()).limit(limit).offset(offset))
        return list(result.scalars().all()), total

    async def create(self, admin: User, body: CouponIn) -> Coupon:
        code = body.code.upper()
        if (await self._session.execute(select(Coupon.id).where(Coupon.code == code))).first() is not None:
            raise ConflictError("A coupon with this code already exists.", code="coupon_code_taken")
        if body.restaurant_id is not None and await self._session.get(Restaurant, body.restaurant_id) is None:
            raise NotFoundError("Restaurant not found.")
        coupon = Coupon(
            code=code,
            description=body.description,
            discount_type=body.discount_type,
            value=body.value,
            max_discount=body.max_discount,
            min_order_amount=body.min_order_amount,
            restaurant_id=body.restaurant_id,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            is_active=True,
            usage_limit=body.usage_limit,
            redemption_count=0,
        )
        self._session.add(coupon)
        await self._session.flush()
        record_audit(
            self._session, admin.id, "coupon.create", "coupon", coupon.id,
            {"code": code, "discount_type": body.discount_type, "value": str(body.value)},
        )
        return coupon

    async def update(self, admin: User, coupon_id: uuid.UUID, body: CouponPatchIn) -> Coupon:
        coupon = await self._session.get(Coupon, coupon_id)
        if coupon is None:
            raise NotFoundError("Coupon not found.")
        changes = body.model_dump(exclude_unset=True)
        if "usage_limit" in changes and changes["usage_limit"] is not None and changes["usage_limit"] < coupon.redemption_count:
            raise ConflictError("The usage limit cannot be lower than the number of times the coupon was used.", code="usage_limit_below_use")
        if "ends_at" in changes and changes["ends_at"] is not None and coupon.starts_at and changes["ends_at"] <= coupon.starts_at:
            raise ConflictError("The coupon must end after it starts.", code="window_invalid")
        for field, value in changes.items():
            setattr(coupon, field, value)
        record_audit(self._session, admin.id, "coupon.update", "coupon", coupon.id, {"changes": {k: str(v) for k, v in changes.items()}})
        return coupon


class CommissionService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def settings(self) -> Decimal:
        return await default_commission(self._session)

    async def set_default(self, admin: User, percent: Decimal, now: datetime) -> Decimal:
        previous = await default_commission(self._session)
        row = await self._session.get(PlatformSetting, DEFAULT_COMMISSION_KEY)
        if row is None:
            row = PlatformSetting(key=DEFAULT_COMMISSION_KEY, value={}, updated_at=now)
            self._session.add(row)
        row.value = {"percent": str(percent)}
        row.updated_at = now
        row.updated_by_user_id = admin.id
        record_audit(
            self._session, admin.id, "settings.default_commission", "platform_setting", DEFAULT_COMMISSION_KEY,
            {"from": str(previous), "to": str(percent)},
        )
        return percent

    async def list(self, *, limit: int, offset: int) -> tuple[list[tuple[Restaurant, Decimal | None]], int]:
        base = select(Restaurant)
        total = await _count(self._session, base)
        result = await self._session.execute(
            select(Restaurant, RestaurantCommission.percent)
            .outerjoin(RestaurantCommission, RestaurantCommission.restaurant_id == Restaurant.id)
            .order_by(Restaurant.name)
            .limit(limit)
            .offset(offset)
        )
        return [(row[0], row[1]) for row in result.all()], total

    async def set_for_restaurant(self, admin: User, restaurant_id: uuid.UUID, percent: Decimal | None, now: datetime) -> None:
        restaurant = await self._session.get(Restaurant, restaurant_id)
        if restaurant is None:
            raise NotFoundError("Restaurant not found.")
        if percent is None:
            await self._session.execute(delete(RestaurantCommission).where(RestaurantCommission.restaurant_id == restaurant_id))
        else:
            row = await self._session.get(RestaurantCommission, restaurant_id)
            if row is None:
                self._session.add(RestaurantCommission(restaurant_id=restaurant_id, percent=percent, updated_at=now, updated_by_user_id=admin.id))
            else:
                row.percent = percent
                row.updated_at = now
                row.updated_by_user_id = admin.id
        record_audit(
            self._session, admin.id, "commission.update", "restaurant", restaurant_id,
            {"percent": None if percent is None else str(percent)},
        )


class MonitorService:
    """Read-only views for operators. Customer contact details are left out on purpose."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def orders(self, *, status: str | None, restaurant_id: uuid.UUID | None, limit: int, offset: int) -> list[Order]:
        query = select(Order)
        if status:
            query = query.where(Order.status == status)
        if restaurant_id:
            query = query.where(Order.restaurant_id == restaurant_id)
        result = await self._session.execute(query.order_by(Order.created_at.desc()).limit(limit).offset(offset))
        return list(result.scalars().all())

    async def payments(self, *, status: str | None, limit: int) -> list[tuple[Payment, str]]:
        query = select(Payment, Order.order_number).join(Order, Order.id == Payment.order_id)
        if status:
            query = query.where(Payment.status == status)
        result = await self._session.execute(query.order_by(Payment.created_at.desc()).limit(limit))
        return [(row[0], row[1]) for row in result.all()]

    async def refunds(self, *, status: str | None, limit: int) -> list[tuple[Refund, str]]:
        query = select(Refund, Order.order_number).join(Order, Order.id == Refund.order_id)
        if status:
            query = query.where(Refund.status == status)
        result = await self._session.execute(query.order_by(Refund.created_at.desc()).limit(limit))
        return [(row[0], row[1]) for row in result.all()]

    async def audit(self, *, entity_type: str | None, actor_user_id: uuid.UUID | None, limit: int, offset: int) -> tuple[list[tuple[AuditLog, str | None]], int]:
        filters = []
        if entity_type:
            filters.append(AuditLog.entity_type == entity_type)
        if actor_user_id:
            filters.append(AuditLog.actor_user_id == actor_user_id)
        base = select(AuditLog).where(*filters)
        total = await _count(self._session, base)
        result = await self._session.execute(
            select(AuditLog, User.email)
            .outerjoin(User, User.id == AuditLog.actor_user_id)
            .where(*filters)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return [(row[0], row[1]) for row in result.all()], total
