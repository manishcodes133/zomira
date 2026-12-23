import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.delivery.schemas import PartnerReviewOut, ReviewReasonIn
from app.modules.delivery.service import AdminDeliveryService
from app.modules.users.models import User
from app.shared.clock import Now
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/admin/delivery-partners", tags=["admin: delivery"])

REVIEW = Depends(require_permissions(PermissionCode.ADMIN_DELIVERY_PARTNERS_REVIEW))


@router.get("", response_model=Page[PartnerReviewOut], summary="Partner applications, oldest first")
async def list_partners(
    session: DbSession,
    page: PageParams = Depends(),
    status: Literal["pending_review", "approved", "rejected", "suspended"] | None = Query(default=None),
    _: User = REVIEW,
) -> Page[PartnerReviewOut]:
    items, total = await AdminDeliveryService(session).list_partners(status, page.limit, page.offset)
    return Page[PartnerReviewOut](items=items, total=total, limit=page.limit, offset=page.offset)


@router.post("/{partner_id}/approve", response_model=PartnerReviewOut, summary="Approve an application")
async def approve(partner_id: uuid.UUID, session: DbSession, admin: User = REVIEW, now: datetime = Now) -> PartnerReviewOut:
    return await AdminDeliveryService(session).approve(partner_id, admin, now)


@router.post("/{partner_id}/reject", response_model=PartnerReviewOut, summary="Reject an application with a reason")
async def reject(
    partner_id: uuid.UUID, body: ReviewReasonIn, session: DbSession, admin: User = REVIEW, now: datetime = Now
) -> PartnerReviewOut:
    return await AdminDeliveryService(session).reject(partner_id, admin, body.reason, now)


@router.post("/{partner_id}/reinstate", response_model=PartnerReviewOut, summary="Reinstate a suspended partner")
async def reinstate(partner_id: uuid.UUID, session: DbSession, admin: User = REVIEW, now: datetime = Now) -> PartnerReviewOut:
    return await AdminDeliveryService(session).reinstate(partner_id, admin, now)


@router.post("/{partner_id}/suspend", response_model=PartnerReviewOut, summary="Suspend an approved partner")
async def suspend(
    partner_id: uuid.UUID, body: ReviewReasonIn, session: DbSession, admin: User = REVIEW, now: datetime = Now
) -> PartnerReviewOut:
    return await AdminDeliveryService(session).suspend(partner_id, admin, body.reason, now)
