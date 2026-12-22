import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.delivery.constants import ACTIVE_DELIVERY_STATUSES, DeliveryStatus, OfferStatus, PartnerStatus
from app.modules.delivery.models import Delivery, DeliveryLocation, DeliveryOffer, DeliveryPartner, DeliveryStatusHistory
from app.modules.orders.models import Order
from app.modules.restaurants.models import Restaurant
from app.modules.users.models import User


class DeliveryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # Partners

    async def partner_for_user(self, user_id: uuid.UUID) -> DeliveryPartner | None:
        result = await self._session.execute(select(DeliveryPartner).where(DeliveryPartner.user_id == user_id))
        return result.scalar_one_or_none()

    async def lock_partner(self, partner_id: uuid.UUID) -> DeliveryPartner | None:
        result = await self._session.execute(
            select(DeliveryPartner).where(DeliveryPartner.id == partner_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def partner_with_user(self, partner_id: uuid.UUID) -> tuple[DeliveryPartner, User] | None:
        result = await self._session.execute(
            select(DeliveryPartner, User).join(User, User.id == DeliveryPartner.user_id).where(DeliveryPartner.id == partner_id)
        )
        row = result.one_or_none()
        return (row[0], row[1]) if row else None

    async def partners_for_review(self, status: str | None, limit: int, offset: int) -> tuple[list[tuple[DeliveryPartner, User]], int]:
        query = select(DeliveryPartner, User).join(User, User.id == DeliveryPartner.user_id)
        if status is not None:
            query = query.where(DeliveryPartner.status == status)
        total = (await self._session.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
        result = await self._session.execute(
            query.order_by(DeliveryPartner.created_at).limit(limit).offset(offset)
        )
        return [(row[0], row[1]) for row in result.all()], total

    async def approved_online_candidates(self, delivery_id: uuid.UUID, limit: int) -> list[DeliveryPartner]:
        """Approved, online partners who have not already been offered this delivery. Locked with SKIP LOCKED: a
        partner another dispatch is holding is skipped rather than waited for, so dispatches cannot deadlock."""
        already_offered = exists().where(
            DeliveryOffer.delivery_id == delivery_id, DeliveryOffer.partner_id == DeliveryPartner.id
        )
        result = await self._session.execute(
            select(DeliveryPartner)
            .where(
                DeliveryPartner.status == PartnerStatus.APPROVED.value,
                DeliveryPartner.availability == "online",
                ~already_offered,
            )
            .order_by(DeliveryPartner.id)
            .limit(limit)
            .with_for_update(skip_locked=True, of=DeliveryPartner)
        )
        return list(result.scalars().all())

    async def open_load(self, partner_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        """Active deliveries plus pending offers, per partner, in two queries."""
        if not partner_ids:
            return {}
        active = await self._session.execute(
            select(Delivery.partner_id, func.count())
            .where(Delivery.partner_id.in_(partner_ids), Delivery.status.in_(ACTIVE_DELIVERY_STATUSES))
            .group_by(Delivery.partner_id)
        )
        pending = await self._session.execute(
            select(DeliveryOffer.partner_id, func.count())
            .where(DeliveryOffer.partner_id.in_(partner_ids), DeliveryOffer.status == OfferStatus.OFFERED.value)
            .group_by(DeliveryOffer.partner_id)
        )
        load = {partner_id: 0 for partner_id in partner_ids}
        for partner_id, count in active.all():
            load[partner_id] += count
        for partner_id, count in pending.all():
            load[partner_id] += count
        return load

    async def active_count(self, partner_id: uuid.UUID) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(Delivery).where(
                Delivery.partner_id == partner_id, Delivery.status.in_(ACTIVE_DELIVERY_STATUSES)
            )
        )
        return result.scalar_one()

    async def pending_offer_count(self, partner_id: uuid.UUID) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(DeliveryOffer).where(
                DeliveryOffer.partner_id == partner_id, DeliveryOffer.status == OfferStatus.OFFERED.value
            )
        )
        return result.scalar_one()

    # Deliveries

    async def lock_delivery(self, delivery_id: uuid.UUID) -> Delivery | None:
        result = await self._session.execute(
            select(Delivery).where(Delivery.id == delivery_id).with_for_update(of=Delivery)
        )
        return result.scalar_one_or_none()

    async def open_offer(self, delivery_id: uuid.UUID) -> DeliveryOffer | None:
        result = await self._session.execute(
            select(DeliveryOffer).where(
                DeliveryOffer.delivery_id == delivery_id, DeliveryOffer.status == OfferStatus.OFFERED.value
            )
        )
        return result.scalar_one_or_none()

    async def offer_for_partner(self, delivery_id: uuid.UUID, partner_id: uuid.UUID) -> DeliveryOffer | None:
        result = await self._session.execute(
            select(DeliveryOffer).where(DeliveryOffer.delivery_id == delivery_id, DeliveryOffer.partner_id == partner_id)
        )
        return result.scalar_one_or_none()

    async def due_offer_delivery_ids(self, now: datetime, limit: int) -> list[uuid.UUID]:
        result = await self._session.execute(
            select(DeliveryOffer.delivery_id)
            .where(DeliveryOffer.status == OfferStatus.OFFERED.value, DeliveryOffer.expires_at < now)
            .order_by(DeliveryOffer.expires_at)
            .limit(limit)
        )
        return list(dict.fromkeys(result.scalars().all()))

    async def waiting_delivery_ids(self, limit: int) -> list[uuid.UUID]:
        result = await self._session.execute(
            select(Delivery.id)
            .where(Delivery.status == DeliveryStatus.SEARCHING.value)
            .order_by(Delivery.ready_at, Delivery.id)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def pending_offers_for_partner(self, partner_id: uuid.UUID, now: datetime) -> list[tuple[DeliveryOffer, Delivery, Order, Restaurant]]:
        result = await self._session.execute(
            select(DeliveryOffer, Delivery, Order, Restaurant)
            .join(Delivery, Delivery.id == DeliveryOffer.delivery_id)
            .join(Order, Order.id == Delivery.order_id)
            .join(Restaurant, Restaurant.id == Delivery.restaurant_id)
            .where(
                DeliveryOffer.partner_id == partner_id,
                DeliveryOffer.status == OfferStatus.OFFERED.value,
                DeliveryOffer.expires_at > now,
            )
            .order_by(DeliveryOffer.offered_at)
        )
        return [(row[0], row[1], row[2], row[3]) for row in result.all()]

    async def delivery_detail(self, delivery_id: uuid.UUID, partner_id: uuid.UUID | None = None) -> tuple[Delivery, Order, Restaurant] | None:
        query = (
            select(Delivery, Order, Restaurant)
            .join(Order, Order.id == Delivery.order_id)
            .join(Restaurant, Restaurant.id == Delivery.restaurant_id)
            .where(Delivery.id == delivery_id)
            .options(selectinload(Delivery.history))
            .execution_options(populate_existing=True)
        )
        if partner_id is not None:
            query = query.where(Delivery.partner_id == partner_id)
        row = (await self._session.execute(query)).one_or_none()
        return (row[0], row[1], row[2]) if row else None

    async def deliveries_for_partner(self, partner_id: uuid.UUID, limit: int) -> list[tuple[Delivery, Order, Restaurant]]:
        result = await self._session.execute(
            select(Delivery, Order, Restaurant)
            .join(Order, Order.id == Delivery.order_id)
            .join(Restaurant, Restaurant.id == Delivery.restaurant_id)
            .where(Delivery.partner_id == partner_id)
            .order_by(Delivery.ready_at.desc(), Delivery.id)
            .limit(limit)
            .options(selectinload(Delivery.history))
        )
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def partner_stats(self, partner_id: uuid.UUID, day_start: datetime) -> tuple[int, int, Decimal]:
        delivered = await self._session.execute(
            select(func.count()).select_from(Delivery).where(
                Delivery.partner_id == partner_id, Delivery.status == DeliveryStatus.DELIVERED.value
            )
        )
        today = await self._session.execute(
            select(func.count()).select_from(Delivery).where(
                Delivery.partner_id == partner_id,
                Delivery.status == DeliveryStatus.DELIVERED.value,
                Delivery.delivered_at >= day_start,
            )
        )
        cod = await self._session.execute(
            select(func.coalesce(func.sum(Delivery.cod_amount), 0)).where(
                Delivery.partner_id == partner_id, Delivery.cod_collected_at.is_not(None)
            )
        )
        return delivered.scalar_one(), today.scalar_one(), cod.scalar_one()

    async def active_order_ids(self, partner_id: uuid.UUID) -> list[uuid.UUID]:
        result = await self._session.execute(
            select(Delivery.order_id).where(
                Delivery.partner_id == partner_id, Delivery.status.in_(ACTIVE_DELIVERY_STATUSES)
            )
        )
        return list(result.scalars().all())

    async def add_location(self, partner: DeliveryPartner, latitude: float, longitude: float, now: datetime) -> None:
        self._session.add(
            DeliveryLocation(partner_id=partner.id, latitude=latitude, longitude=longitude, recorded_at=now)
        )

    async def restaurant(self, restaurant_id: uuid.UUID) -> Restaurant | None:
        return await self._session.get(Restaurant, restaurant_id)


def status_row(delivery_id: uuid.UUID, from_status: str | None, to_status: str, actor: str, user_id: uuid.UUID | None, note: str | None, now: datetime) -> DeliveryStatusHistory:
    return DeliveryStatusHistory(
        delivery_id=delivery_id,
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        actor_user_id=user_id,
        note=note,
        created_at=now,
    )

