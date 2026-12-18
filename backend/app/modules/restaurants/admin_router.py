import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.restaurants.review_service import RestaurantReviewService
from app.modules.restaurants.schemas import RejectRequest, RestaurantResponse, SuspendRequest
from app.modules.users.models import User
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/admin/restaurants", tags=["admin: restaurants"])

REVIEW = Depends(require_permissions(PermissionCode.ADMIN_RESTAURANTS_REVIEW))


@router.get("", response_model=Page[RestaurantResponse], summary="Review queue (oldest submissions first)")
async def list_for_review(
    session: DbSession,
    page: PageParams = Depends(),
    status: Literal["draft", "pending_approval", "approved", "rejected", "suspended"] | None = Query(default=None),
    _: User = REVIEW,
) -> Page[RestaurantResponse]:
    restaurants, total = await RestaurantReviewService(session).list_for_review(
        status, limit=page.limit, offset=page.offset
    )
    items = [RestaurantResponse.from_restaurant(r, my_role="admin") for r in restaurants]
    return Page[RestaurantResponse](items=items, total=total, limit=page.limit, offset=page.offset)


@router.post("/{restaurant_id}/approve", response_model=RestaurantResponse, summary="Approve a registration")
async def approve(restaurant_id: uuid.UUID, session: DbSession, admin: User = REVIEW) -> RestaurantResponse:
    restaurant = await RestaurantReviewService(session).approve(restaurant_id, admin)
    return RestaurantResponse.from_restaurant(restaurant, my_role="admin")


@router.post("/{restaurant_id}/reject", response_model=RestaurantResponse, summary="Reject with a reason")
async def reject(
    restaurant_id: uuid.UUID,
    body: RejectRequest,
    session: DbSession,
    admin: User = REVIEW,
) -> RestaurantResponse:
    restaurant = await RestaurantReviewService(session).reject(restaurant_id, admin, body.reason)
    return RestaurantResponse.from_restaurant(restaurant, my_role="admin")


@router.post("/{restaurant_id}/suspend", response_model=RestaurantResponse, summary="Suspend an approved restaurant")
async def suspend(
    restaurant_id: uuid.UUID,
    body: SuspendRequest,
    session: DbSession,
    admin: User = REVIEW,
) -> RestaurantResponse:
    restaurant = await RestaurantReviewService(session).suspend(restaurant_id, admin, body.reason)
    return RestaurantResponse.from_restaurant(restaurant, my_role="admin")


@router.post("/{restaurant_id}/reactivate", response_model=RestaurantResponse, summary="Reactivate a suspended restaurant")
async def reactivate(restaurant_id: uuid.UUID, session: DbSession, admin: User = REVIEW) -> RestaurantResponse:
    restaurant = await RestaurantReviewService(session).reactivate(restaurant_id, admin)
    return RestaurantResponse.from_restaurant(restaurant, my_role="admin")
