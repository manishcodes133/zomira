import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError
from app.core.permissions import RoleName
from app.modules.delivery.constants import (
    Availability,
    DeliveryActor,
    DeliveryStatus,
    OfferStatus,
    PartnerStatus,
)
from app.modules.delivery.dispatch import offer_next, offer_waiting_deliveries, set_status, sweep_expired_offers
from app.modules.delivery.errors import (
    CapacityReachedError,
    CashNotCollectedError,
    DeliveryTransitionError,
    OfferClosedError,
    PartnerNotApprovedError,
)
from app.modules.delivery.models import DeliveryOffer, DeliveryPartner
from app.modules.delivery.repository import DeliveryRepository
from app.modules.delivery.schemas import (
    AvailabilityIn,
    CashCollectionIn,
    DeliveryOut,
    LocationIn,
    OfferOut,
    PartnerOut,
    PartnerRegisterIn,
    PartnerReviewOut,
    StatsOut,
)
from app.modules.delivery.views import delivery_out, partner_out, partner_review_out
from app.modules.admin.service import record_audit
from app.modules.notifications.service import notify
from app.modules.orders.constants import Actor, OrderStatus, PaymentAttemptStatus, PaymentMethod, PaymentStatus
from app.modules.orders.lifecycle import transition
from app.modules.orders.repository import OrderRepository
from app.modules.users.models import User
from app.modules.users.roles import grant_role, revoke_role
from app.realtime.outbox import commit_and_publish, queue_event
from app.realtime.topics import order_channel
from app.shared.clock import RESTAURANT_TIMEZONE

LIST_LIMIT = 50


class DeliveryService:
    """Partner-facing delivery operations. Each action checks the partner's approval and that the delivery is theirs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = DeliveryRepository(session)

    # Registration and availability

    async def register(self, user: User, body: PartnerRegisterIn, now: datetime) -> PartnerOut:
        existing = await self._repo.partner_for_user(user.id)
        if existing is not None:
            raise ConflictError("You have already applied to deliver with ZOMIRA.", code="already_registered")
        partner = DeliveryPartner(
            user_id=user.id,
            status=PartnerStatus.PENDING_REVIEW.value,
            availability=Availability.OFFLINE.value,
            vehicle_type=body.vehicle_type,
            vehicle_number=body.vehicle_number.strip().upper() if body.vehicle_number else None,
            city=body.city.strip(),
        )
        self._session.add(partner)
        await commit_and_publish(self._session)
        return partner_out(partner)

    async def my_profile(self, user: User) -> PartnerOut:
        partner = await self._require_profile(user)
        return partner_out(partner)

    async def set_availability(self, user: User, body: AvailabilityIn, now: datetime) -> PartnerOut:
        partner = await self._require_approved(user)
        partner.availability = Availability.ONLINE.value if body.online else Availability.OFFLINE.value
        if body.online:
            await offer_waiting_deliveries(self._session, now)
        await commit_and_publish(self._session)
        return partner_out(partner)

    async def update_location(self, user: User, body: LocationIn, now: datetime) -> PartnerOut:
        partner = await self._require_approved(user)
        await self._repo.add_location(partner, body.latitude, body.longitude, now)
        partner.last_latitude = round(Decimal(str(body.latitude)), 6)
        partner.last_longitude = round(Decimal(str(body.longitude)), 6)
        partner.last_location_at = now
        # Live tracking: only the customers of orders this partner is carrying hear the location.
        for order_id in await self._repo.active_order_ids(partner.id):
            queue_event(
                self._session,
                order_channel(order_id),
                "delivery.location",
                {"latitude": body.latitude, "longitude": body.longitude, "order_id": str(order_id)},
                now,
            )
        await commit_and_publish(self._session)
        return partner_out(partner)

    # Offers

    async def list_offers(self, user: User, now: datetime) -> list[OfferOut]:
        partner = await self._require_approved(user)
        await sweep_expired_offers(self._session, now)
        rows = await self._repo.pending_offers_for_partner(partner.id, now)
        await commit_and_publish(self._session)
        return [
            OfferOut(
                id=offer.id,
                delivery_id=delivery.id,
                restaurant_name=restaurant.name,
                restaurant_city=restaurant.city,
                distance_km=offer.distance_km,
                cod_amount=delivery.cod_amount,
                offered_at=offer.offered_at,
                expires_at=offer.expires_at,
            )
            for offer, delivery, _order, restaurant in rows
        ]

    async def accept_offer(self, user: User, offer_id: uuid.UUID, now: datetime) -> DeliveryOut:
        partner = await self._require_approved(user)
        offer = await self._offer_for_user(partner, offer_id)
        delivery = await self._repo.lock_delivery(offer.delivery_id)
        if delivery is None:
            raise NotFoundError("Offer not found.")
        # Re-read under the delivery lock: the offer may have been closed or re-offered meanwhile.
        offer = await self._repo.offer_for_partner(delivery.id, partner.id)
        if offer is None or offer.status != OfferStatus.OFFERED.value or offer.expires_at <= now:
            raise OfferClosedError()
        if delivery.status != DeliveryStatus.OFFERED.value:
            raise OfferClosedError()
        if partner.availability != Availability.ONLINE.value:
            raise OfferClosedError()
        partner = await self._repo.lock_partner(partner.id) or partner  # serialises capacity checks
        if await self._repo.active_count(partner.id) >= get_settings().delivery_max_active_per_partner:
            raise CapacityReachedError(get_settings().delivery_max_active_per_partner)

        offer.status = OfferStatus.ACCEPTED.value
        offer.responded_at = now
        delivery.partner_id = partner.id
        delivery.assigned_at = now
        await set_status(
            self._session, delivery, DeliveryStatus.ASSIGNED, now, actor=DeliveryActor.PARTNER, user_id=user.id, note="Accepted by a partner."
        )
        await commit_and_publish(self._session)
        return await self._detail(delivery.id, for_partner=True)

    async def decline_offer(self, user: User, offer_id: uuid.UUID, now: datetime) -> None:
        partner = await self._require_approved(user)
        offer = await self._offer_for_user(partner, offer_id)
        delivery = await self._repo.lock_delivery(offer.delivery_id)
        if delivery is None:
            raise NotFoundError("Offer not found.")
        offer = await self._repo.offer_for_partner(delivery.id, partner.id)
        if offer is None or offer.status != OfferStatus.OFFERED.value or offer.expires_at <= now:
            raise OfferClosedError()
        offer.status = OfferStatus.REJECTED.value
        offer.responded_at = now
        await set_status(
            self._session, delivery, DeliveryStatus.SEARCHING, now, actor=DeliveryActor.PARTNER, user_id=user.id, note="Declined by a partner."
        )
        await offer_next(self._session, delivery, now)
        await commit_and_publish(self._session)

    # Deliveries

    async def list_deliveries(self, user: User, limit: int) -> list[DeliveryOut]:
        partner = await self._require_approved(user)
        rows = await self._repo.deliveries_for_partner(partner.id, min(limit, LIST_LIMIT))
        return [delivery_out(d, o, r, for_partner=True) for d, o, r in rows]

    async def get_delivery(self, user: User, delivery_id: uuid.UUID) -> DeliveryOut:
        partner = await self._require_profile(user)
        return await self._detail(delivery_id, for_partner=True, partner_id=partner.id)

    async def pick_up(self, user: User, delivery_id: uuid.UUID, now: datetime) -> DeliveryOut:
        return await self._advance(
            user, delivery_id, now,
            expected=DeliveryStatus.ASSIGNED, target=DeliveryStatus.PICKED_UP,
            order_target=OrderStatus.PICKED_UP, note="Picked up from the restaurant.",
        )

    async def start_trip(self, user: User, delivery_id: uuid.UUID, now: datetime) -> DeliveryOut:
        return await self._advance(
            user, delivery_id, now,
            expected=DeliveryStatus.PICKED_UP, target=DeliveryStatus.OUT_FOR_DELIVERY,
            order_target=OrderStatus.OUT_FOR_DELIVERY, note="On the way to the customer.",
        )

    async def complete(self, user: User, delivery_id: uuid.UUID, body: CashCollectionIn, now: datetime) -> DeliveryOut:
        return await self._advance(
            user, delivery_id, now,
            expected=DeliveryStatus.OUT_FOR_DELIVERY, target=DeliveryStatus.DELIVERED,
            order_target=OrderStatus.DELIVERED, note="Delivered to the customer.", cash_collected=body.cash_collected,
        )

    async def release(self, user: User, delivery_id: uuid.UUID, reason: str | None, now: datetime) -> DeliveryOut:
        """A partner gives back an assigned delivery before pickup. It goes back to the search, without this partner."""
        partner = await self._require_approved(user)
        delivery = await self._repo.lock_delivery(delivery_id)
        if delivery is None or delivery.partner_id != partner.id:
            raise NotFoundError("Delivery not found.")
        if delivery.status != DeliveryStatus.ASSIGNED.value:
            raise DeliveryTransitionError("Only an assigned delivery can be given back, and only before pickup.")
        offer = await self._repo.offer_for_partner(delivery.id, partner.id)
        if offer is not None:
            offer.status = OfferStatus.RELEASED.value
            offer.responded_at = now
        delivery.partner_id = None
        delivery.assigned_at = None
        await set_status(
            self._session, delivery, DeliveryStatus.SEARCHING, now,
            actor=DeliveryActor.PARTNER, user_id=user.id, note=reason or "Given back by the partner.",
        )
        await offer_next(self._session, delivery, now)
        await commit_and_publish(self._session)
        return await self._detail(delivery_id, for_partner=True)

    async def stats(self, user: User, now: datetime) -> StatsOut:
        partner = await self._require_approved(user)
        local_now = now.astimezone(RESTAURANT_TIMEZONE)
        day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        delivered, today, cod = await self._repo.partner_stats(partner.id, day_start)
        return StatsOut(
            delivered_total=delivered,
            delivered_today=today,
            cod_collected_total=Decimal(cod),
            open_deliveries=await self._repo.active_count(partner.id),
            pending_offers=await self._repo.pending_offer_count(partner.id),
        )

    # Shared helpers

    async def _advance(
        self,
        user: User,
        delivery_id: uuid.UUID,
        now: datetime,
        *,
        expected: DeliveryStatus,
        target: DeliveryStatus,
        order_target: OrderStatus,
        note: str,
        cash_collected: bool = False,
    ) -> DeliveryOut:
        partner = await self._require_approved(user)
        found = await self._repo.delivery_detail(delivery_id, partner.id)
        if found is None:
            raise NotFoundError("Delivery not found.")
        order_id = found[1].id

        # Lock the order first, then the delivery, so this path agrees with the restaurant's status changes.
        order = await OrderRepository(self._session).lock(order_id)
        delivery = await self._repo.lock_delivery(delivery_id)
        if order is None or delivery is None or delivery.partner_id != partner.id:
            raise NotFoundError("Delivery not found.")
        if delivery.status != expected.value:
            raise DeliveryTransitionError(f"This delivery is {delivery.status.replace('_', ' ')}, so it cannot be updated that way.")

        cod = order.payment_method == PaymentMethod.COD.value
        if target == DeliveryStatus.DELIVERED and cod and not cash_collected:
            raise CashNotCollectedError()

        await transition(self._session, order, order_target, actor=Actor.DELIVERY, now=now, actor_user_id=user.id, note=note)
        await set_status(self._session, delivery, target, now, actor=DeliveryActor.PARTNER, user_id=user.id, note=note)
        if target == DeliveryStatus.PICKED_UP:
            delivery.picked_up_at = now
        if target == DeliveryStatus.DELIVERED:
            delivery.delivered_at = now
            if cod:
                delivery.cod_collected_at = now
                order.payment_status = PaymentStatus.PAID.value
                for attempt in order.payments:
                    if attempt.status == PaymentAttemptStatus.COD_PENDING.value:
                        attempt.status = PaymentAttemptStatus.PAID.value
        await commit_and_publish(self._session)
        return await self._detail(delivery_id, for_partner=True)

    async def _detail(self, delivery_id: uuid.UUID, *, for_partner: bool, partner_id: uuid.UUID | None = None) -> DeliveryOut:
        found = await self._repo.delivery_detail(delivery_id, partner_id)
        if found is None:
            raise NotFoundError("Delivery not found.")
        delivery, order, restaurant = found
        return delivery_out(delivery, order, restaurant, for_partner=for_partner)

    async def _offer_for_user(self, partner: DeliveryPartner, offer_id: uuid.UUID) -> DeliveryOffer:
        result = await self._session.execute(
            select(DeliveryOffer).where(DeliveryOffer.id == offer_id, DeliveryOffer.partner_id == partner.id)
        )
        offer = result.scalar_one_or_none()
        if offer is None:
            raise NotFoundError("Offer not found.")
        return offer

    async def _require_profile(self, user: User) -> DeliveryPartner:
        partner = await self._repo.partner_for_user(user.id)
        if partner is None:
            raise NotFoundError("You have not applied to deliver with ZOMIRA yet.")
        return partner

    async def _require_approved(self, user: User) -> DeliveryPartner:
        partner = await self._require_profile(user)
        if partner.status != PartnerStatus.APPROVED.value:
            raise PartnerNotApprovedError()
        return partner


class AdminDeliveryService:
    """Platform administration of partner applications."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = DeliveryRepository(session)

    async def list_partners(self, status: str | None, limit: int, offset: int) -> tuple[list[PartnerReviewOut], int]:
        rows, total = await self._repo.partners_for_review(status, limit, offset)
        return [partner_review_out(partner, user) for partner, user in rows], total

    async def approve(self, partner_id: uuid.UUID, admin: User, now: datetime) -> PartnerReviewOut:
        partner, user = await self._load(partner_id)
        if partner.status == PartnerStatus.APPROVED.value:
            raise ConflictError("This partner is already approved.", code="already_approved")
        partner.status = PartnerStatus.APPROVED.value
        partner.review_note = None
        partner.reviewed_at = now
        partner.reviewed_by_user_id = admin.id
        record_audit(self._session, admin.id, "delivery_partner.approve", "delivery_partner", partner.id)
        await grant_role(self._session, user.id, RoleName.DELIVERY_PARTNER)
        notify(self._session, user_id=user.id, kind="delivery.approved", title="Application approved",
               body="You can now go online and receive delivery offers.", now=now, email=True)
        await commit_and_publish(self._session)
        return partner_review_out(partner, user)

    async def reject(self, partner_id: uuid.UUID, admin: User, reason: str, now: datetime) -> PartnerReviewOut:
        partner, user = await self._load(partner_id)
        if partner.status != PartnerStatus.PENDING_REVIEW.value:
            raise ConflictError("Only a pending application can be rejected.", code="invalid_review_state")
        partner.status = PartnerStatus.REJECTED.value
        partner.availability = Availability.OFFLINE.value
        partner.review_note = reason
        partner.reviewed_at = now
        partner.reviewed_by_user_id = admin.id
        record_audit(self._session, admin.id, "delivery_partner.reject", "delivery_partner", partner.id, {"reason": reason})
        notify(self._session, user_id=user.id, kind="delivery.rejected", title="Application not approved",
               body=f"Your application was not approved. Reason: {reason}", now=now, email=True)
        await commit_and_publish(self._session)
        return partner_review_out(partner, user)

    async def suspend(self, partner_id: uuid.UUID, admin: User, reason: str, now: datetime) -> PartnerReviewOut:
        partner, user = await self._load(partner_id)
        if partner.status != PartnerStatus.APPROVED.value:
            raise ConflictError("Only an approved partner can be suspended.", code="invalid_review_state")
        partner.status = PartnerStatus.SUSPENDED.value
        partner.availability = Availability.OFFLINE.value
        partner.review_note = reason
        partner.reviewed_at = now
        partner.reviewed_by_user_id = admin.id
        record_audit(self._session, admin.id, "delivery_partner.suspend", "delivery_partner", partner.id, {"reason": reason})
        await revoke_role(self._session, user.id, RoleName.DELIVERY_PARTNER)
        notify(self._session, user_id=user.id, kind="delivery.suspended", title="Account suspended",
               body=f"Your delivery account has been suspended. Reason: {reason}", now=now, email=True)
        await commit_and_publish(self._session)
        return partner_review_out(partner, user)

    async def reinstate(self, partner_id: uuid.UUID, admin: User, now: datetime) -> PartnerReviewOut:
        partner, user = await self._load(partner_id)
        if partner.status != PartnerStatus.SUSPENDED.value:
            raise ConflictError("Only a suspended partner can be reinstated.", code="invalid_review_state")
        partner.status = PartnerStatus.APPROVED.value
        partner.review_note = None
        partner.reviewed_at = now
        partner.reviewed_by_user_id = admin.id
        record_audit(self._session, admin.id, "delivery_partner.reinstate", "delivery_partner", partner.id)
        await grant_role(self._session, user.id, RoleName.DELIVERY_PARTNER)
        notify(self._session, user_id=user.id, kind="delivery.approved", title="Account reinstated",
               body="Your delivery account is active again.", now=now, email=True)
        await commit_and_publish(self._session)
        return partner_review_out(partner, user)

    async def _load(self, partner_id: uuid.UUID) -> tuple[DeliveryPartner, User]:
        row = await self._repo.partner_with_user(partner_id)
        if row is None:
            raise NotFoundError("Delivery partner not found.")
        return row
