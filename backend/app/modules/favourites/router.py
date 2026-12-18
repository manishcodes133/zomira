import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.discovery.schemas import RestaurantCardOut
from app.modules.favourites.service import FavouriteService
from app.modules.users.models import User
from app.shared.clock import Now
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/favourites", tags=["favourites"])

# Every customer holds profile:read. Saving restaurants reuses it rather than adding a permission in this phase.
CUSTOMER = Depends(require_permissions(PermissionCode.PROFILE_READ))


@router.get("", response_model=Page[RestaurantCardOut], summary="Restaurants you have saved")
async def list_favourites(
    session: DbSession,
    page: PageParams = Depends(),
    now: datetime = Now,
    user: User = CUSTOMER,
) -> Page[RestaurantCardOut]:
    return await FavouriteService(session).list(user, now=now, limit=page.limit, offset=page.offset)


@router.put(
    "/{restaurant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Save a restaurant (idempotent)",
)
async def add_favourite(restaurant_id: uuid.UUID, session: DbSession, user: User = CUSTOMER) -> Response:
    await FavouriteService(session).add(user, restaurant_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{restaurant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a saved restaurant (idempotent)",
)
async def remove_favourite(restaurant_id: uuid.UUID, session: DbSession, user: User = CUSTOMER) -> Response:
    await FavouriteService(session).remove(user, restaurant_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
