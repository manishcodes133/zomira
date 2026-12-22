import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.delivery.schemas import (
    AvailabilityIn,
    CashCollectionIn,
    DeliveryOut,
    LocationIn,
    OfferOut,
    PartnerOut,
    PartnerRegisterIn,
    ReasonIn,
    StatsOut,
)
from app.modules.delivery.service import DeliveryService
from app.modules.users.models import User
from app.shared.clock import Now

router = APIRouter(prefix="/delivery", tags=["delivery"])

# Anyone signed in may apply. Everything else needs the delivery:work permission, which an administrator grants
# on approval, and the service also checks the partner's approval status.
SIGNED_IN = Depends(require_permissions(PermissionCode.PROFILE_READ))
PARTNER = Depends(require_permissions(PermissionCode.DELIVERY_WORK))


@router.post("/partner", status_code=status.HTTP_201_CREATED, response_model=PartnerOut, summary="Apply to deliver")
async def register(body: PartnerRegisterIn, session: DbSession, user: User = SIGNED_IN, now: datetime = Now) -> PartnerOut:
    return await DeliveryService(session).register(user, body, now)


@router.get("/partner", response_model=PartnerOut, summary="My delivery partner application and status")
async def my_profile(session: DbSession, user: User = SIGNED_IN) -> PartnerOut:
    return await DeliveryService(session).my_profile(user)


@router.post("/partner/availability", response_model=PartnerOut, summary="Go online or offline")
async def set_availability(
    body: AvailabilityIn, session: DbSession, user: User = PARTNER, now: datetime = Now
) -> PartnerOut:
    return await DeliveryService(session).set_availability(user, body, now)


@router.post("/partner/location", response_model=PartnerOut, summary="Share the current location")
async def update_location(body: LocationIn, session: DbSession, user: User = PARTNER, now: datetime = Now) -> PartnerOut:
    return await DeliveryService(session).update_location(user, body, now)


@router.get("/offers", response_model=list[OfferOut], summary="Open offers for me")
async def list_offers(session: DbSession, user: User = PARTNER, now: datetime = Now) -> list[OfferOut]:
    return await DeliveryService(session).list_offers(user, now)


@router.post("/offers/{offer_id}/accept", response_model=DeliveryOut, summary="Accept an offer")
async def accept_offer(offer_id: uuid.UUID, session: DbSession, user: User = PARTNER, now: datetime = Now) -> DeliveryOut:
    return await DeliveryService(session).accept_offer(user, offer_id, now)


@router.post("/offers/{offer_id}/decline", status_code=status.HTTP_204_NO_CONTENT, summary="Decline an offer")
async def decline_offer(offer_id: uuid.UUID, session: DbSession, user: User = PARTNER, now: datetime = Now) -> Response:
    await DeliveryService(session).decline_offer(user, offer_id, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/deliveries", response_model=list[DeliveryOut], summary="My deliveries, newest first (history)")
async def list_deliveries(
    session: DbSession, user: User = PARTNER, limit: int = Query(default=20, ge=1, le=50)
) -> list[DeliveryOut]:
    return await DeliveryService(session).list_deliveries(user, limit)


@router.get("/deliveries/{delivery_id}", response_model=DeliveryOut, summary="One delivery with its status history")
async def get_delivery(delivery_id: uuid.UUID, session: DbSession, user: User = PARTNER) -> DeliveryOut:
    return await DeliveryService(session).get_delivery(user, delivery_id)


@router.post("/deliveries/{delivery_id}/pickup", response_model=DeliveryOut, summary="Picked up from the restaurant")
async def pick_up(delivery_id: uuid.UUID, session: DbSession, user: User = PARTNER, now: datetime = Now) -> DeliveryOut:
    return await DeliveryService(session).pick_up(user, delivery_id, now)


@router.post("/deliveries/{delivery_id}/start", response_model=DeliveryOut, summary="Heading to the customer")
async def start_trip(delivery_id: uuid.UUID, session: DbSession, user: User = PARTNER, now: datetime = Now) -> DeliveryOut:
    return await DeliveryService(session).start_trip(user, delivery_id, now)


@router.post("/deliveries/{delivery_id}/complete", response_model=DeliveryOut, summary="Delivered; confirm cash for COD")
async def complete(
    delivery_id: uuid.UUID, body: CashCollectionIn, session: DbSession, user: User = PARTNER, now: datetime = Now
) -> DeliveryOut:
    return await DeliveryService(session).complete(user, delivery_id, body, now)


@router.post("/deliveries/{delivery_id}/release", response_model=DeliveryOut, summary="Give back an assigned delivery before pickup")
async def release(
    delivery_id: uuid.UUID, body: ReasonIn, session: DbSession, user: User = PARTNER, now: datetime = Now
) -> DeliveryOut:
    return await DeliveryService(session).release(user, delivery_id, body.reason, now)


@router.get("/stats", response_model=StatsOut, summary="Delivery totals for me")
async def stats(session: DbSession, user: User = PARTNER, now: datetime = Now) -> StatsOut:
    return await DeliveryService(session).stats(user, now)
