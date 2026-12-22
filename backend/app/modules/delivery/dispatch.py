"""Offers deliveries to partners and moves them along when offers are declined or time out.

Every function here expects the caller to hold the delivery's row lock (repository.lock_delivery) and to commit after.
The only exception is the partner's own status updates in service.py, which lock the delivery too.

Lock order across the module: the order row, then the delivery row, then partner rows (SKIP LOCKED, never waited on).
"""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.maps.registry import get_distance_provider
from app.modules.delivery.assignment import Candidate, choose_partner
from app.modules.delivery.constants import DeliveryActor, DeliveryStatus, OfferStatus
from app.modules.delivery.models import Delivery, DeliveryOffer
from app.modules.delivery.repository import DeliveryRepository, status_row
from app.modules.orders.constants import PaymentMethod
from app.modules.notifications.service import notify
from app.modules.orders.models import Order
from app.realtime.outbox import queue_event
from app.realtime.topics import order_channel

CANDIDATES_PER_OFFER = 50
SWEEP_LIMIT = 20
PULL_LIMIT = 5


async def open_for_order(session: AsyncSession, order: Order, now: datetime) -> Delivery:
    """Creates the delivery for an order that has just become ready, and offers it to the best partner."""
    cod = order.payment_method == PaymentMethod.COD.value
    delivery = Delivery(
        order_id=order.id,
        restaurant_id=order.restaurant_id,
        status=DeliveryStatus.SEARCHING.value,
        offer_count=0,
        cod_amount=order.total if cod else None,
        ready_at=now,
    )
    session.add(delivery)
    await session.flush()  # the history rows below need the delivery id
    session.add(status_row(delivery.id, None, DeliveryStatus.SEARCHING.value, DeliveryActor.SYSTEM.value, None, "Ready for pickup.", now))
    await offer_next(session, delivery, now)
    return delivery


async def offer_next(session: AsyncSession, delivery: Delivery, now: datetime) -> None:
    """Offers the delivery to the best eligible partner. Marks it searching when nobody is free, and assignment
    failed once the offer limit is reached."""
    settings = get_settings()
    if delivery.offer_count >= settings.delivery_max_offers:
        await set_status(session, delivery, DeliveryStatus.ASSIGNMENT_FAILED, now, note="No partner accepted in time.")
        return

    repo = DeliveryRepository(session)
    restaurant = await repo.restaurant(delivery.restaurant_id)
    origin = _point(restaurant.latitude, restaurant.longitude) if restaurant else None
    provider = get_distance_provider()

    partners = await repo.approved_online_candidates(delivery.id, CANDIDATES_PER_OFFER)
    load = await repo.open_load([partner.id for partner in partners])
    capacity = settings.delivery_max_active_per_partner
    candidates: list[Candidate] = []
    distances: dict[uuid.UUID, float | None] = {}
    for partner in partners:
        if load[partner.id] >= capacity:
            continue
        distance = None
        destination = _point(partner.last_latitude, partner.last_longitude)
        if origin is not None and destination is not None:
            distance = provider.distance_km(origin, destination)
        distances[partner.id] = distance
        candidates.append(Candidate(partner.id, load[partner.id], partner.created_at, distance))

    chosen = choose_partner(candidates, settings.delivery_search_radius_km)
    if chosen is None:
        if delivery.status != DeliveryStatus.SEARCHING.value:
            await set_status(session, delivery, DeliveryStatus.SEARCHING, now, note="Waiting for a delivery partner.")
        return

    distance = distances[chosen.partner_id]
    chosen_partner = next(partner for partner in partners if partner.id == chosen.partner_id)
    offer_distance = Decimal(str(round(distance, 2))) if distance is not None else None
    session.add(
        DeliveryOffer(
            id=uuid.uuid4(),
            delivery_id=delivery.id,
            partner_id=chosen.partner_id,
            status=OfferStatus.OFFERED.value,
            distance_km=offer_distance,
            offered_at=now,
            expires_at=now + timedelta(seconds=settings.delivery_offer_timeout_seconds),
        )
    )
    delivery.offer_count += 1
    await set_status(session, delivery, DeliveryStatus.OFFERED, now, note="Offered to a delivery partner.")
    notify(
        session,
        user_id=chosen_partner.user_id,
        kind="delivery.offer",
        title="New delivery offer",
        body=f"{restaurant.name if restaurant else 'A restaurant'} is ready for pickup."
        + (f" About {offer_distance} km away." if offer_distance is not None else ""),
        now=now,
        data={"delivery_id": str(delivery.id)},
    )


async def sweep_expired_offers(session: AsyncSession, now: datetime) -> None:
    """Closes offers that passed their deadline and offers the delivery onward. Runs lazily when partners use the
    API; a background job replaces this in Phase 10."""
    repo = DeliveryRepository(session)
    for delivery_id in await repo.due_offer_delivery_ids(now, SWEEP_LIMIT):
        delivery = await repo.lock_delivery(delivery_id)
        if delivery is None:
            continue
        offer = await repo.open_offer(delivery.id)
        if offer is None or offer.expires_at >= now:
            continue  # answered or re-offered meanwhile
        offer.status = OfferStatus.EXPIRED.value
        offer.responded_at = now
        if delivery.status == DeliveryStatus.OFFERED.value:
            await set_status(session, delivery, DeliveryStatus.SEARCHING, now, note="The offer expired.")
        await offer_next(session, delivery, now)


async def offer_waiting_deliveries(session: AsyncSession, now: datetime) -> None:
    """Offers deliveries that found no partner earlier. Called when a partner comes online."""
    repo = DeliveryRepository(session)
    for delivery_id in await repo.waiting_delivery_ids(PULL_LIMIT):
        delivery = await repo.lock_delivery(delivery_id)
        if delivery is not None and delivery.status == DeliveryStatus.SEARCHING.value:
            await offer_next(session, delivery, now)


async def set_status(
    session: AsyncSession,
    delivery: Delivery,
    target: DeliveryStatus,
    now: datetime,
    *,
    actor: DeliveryActor = DeliveryActor.SYSTEM,
    user_id: uuid.UUID | None = None,
    note: str | None = None,
) -> None:
    session.add(status_row(delivery.id, delivery.status, target.value, actor.value, user_id, note, now))
    delivery.status = target.value
    queue_event(
        session,
        order_channel(delivery.order_id),
        "delivery.status",
        {"order_id": str(delivery.order_id), "delivery_id": str(delivery.id), "status": target.value},
        now,
    )


def _point(latitude: Decimal | None, longitude: Decimal | None) -> tuple[float, float] | None:
    if latitude is None or longitude is None:
        return None
    return float(latitude), float(longitude)
