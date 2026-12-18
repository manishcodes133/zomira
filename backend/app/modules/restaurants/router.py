import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.restaurant_staff.repository import StaffRepository
from app.modules.restaurants.access import RestaurantAccess, resolve_access
from app.modules.restaurants.models import Restaurant
from app.modules.restaurants.schemas import (
    AvailabilityUpdate,
    CatalogSelection,
    OperatingHoursReplace,
    RestaurantCreate,
    RestaurantResponse,
    RestaurantUpdate,
)
from app.modules.restaurants.service import RestaurantService
from app.modules.users.models import User
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/restaurants", tags=["restaurants"])

VIEW = Depends(require_permissions(PermissionCode.RESTAURANT_VIEW))
MANAGE = Depends(require_permissions(PermissionCode.RESTAURANT_MANAGE))


async def _read(session: AsyncSession, restaurant_id: uuid.UUID, user: User) -> RestaurantAccess:
    return await resolve_access(session, restaurant_id, user)


async def _write(session: AsyncSession, restaurant_id: uuid.UUID, user: User) -> RestaurantAccess:
    return await resolve_access(session, restaurant_id, user, write=True)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=RestaurantResponse,
    summary="Register a restaurant (saved as draft until submitted for review)",
)
async def create_restaurant(
    body: RestaurantCreate,
    session: DbSession,
    user: User = Depends(require_permissions(PermissionCode.RESTAURANT_CREATE)),
) -> RestaurantResponse:
    restaurant = await RestaurantService(session).create(user, body)
    return RestaurantResponse.from_restaurant(restaurant, my_role="owner")


@router.get("/mine", response_model=Page[RestaurantResponse], summary="Restaurants you own or work at")
async def list_my_restaurants(
    session: DbSession,
    page: PageParams = Depends(),
    user: User = VIEW,
) -> Page[RestaurantResponse]:
    restaurants, total = await RestaurantService(session).list_mine(user, limit=page.limit, offset=page.offset)
    memberships = await StaffRepository(session).memberships_for_user(user.id)
    items = [
        RestaurantResponse.from_restaurant(r, my_role=_label(r, user, memberships)) for r in restaurants
    ]
    return Page[RestaurantResponse](items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/{restaurant_id}", response_model=RestaurantResponse, summary="Restaurant details")
async def get_restaurant(
    restaurant_id: uuid.UUID,
    session: DbSession,
    user: User = VIEW,
) -> RestaurantResponse:
    access = await _read(session, restaurant_id, user)
    return RestaurantResponse.from_restaurant(access.restaurant, my_role=access.membership.value)


@router.patch("/{restaurant_id}", response_model=RestaurantResponse, summary="Update restaurant details")
async def update_restaurant(
    restaurant_id: uuid.UUID,
    body: RestaurantUpdate,
    session: DbSession,
    user: User = MANAGE,
) -> RestaurantResponse:
    access = await _write(session, restaurant_id, user)
    restaurant = await RestaurantService(session).update(access, body)
    return RestaurantResponse.from_restaurant(restaurant, my_role=access.membership.value)


@router.post("/{restaurant_id}/submit", response_model=RestaurantResponse, summary="Submit for platform review")
async def submit_restaurant(
    restaurant_id: uuid.UUID,
    session: DbSession,
    user: User = MANAGE,
) -> RestaurantResponse:
    access = await _write(session, restaurant_id, user)
    restaurant = await RestaurantService(session).submit(access)
    return RestaurantResponse.from_restaurant(restaurant, my_role=access.membership.value)


@router.put("/{restaurant_id}/hours", response_model=RestaurantResponse, summary="Replace weekly opening hours")
async def replace_hours(
    restaurant_id: uuid.UUID,
    body: OperatingHoursReplace,
    session: DbSession,
    user: User = MANAGE,
) -> RestaurantResponse:
    access = await _write(session, restaurant_id, user)
    restaurant = await RestaurantService(session).replace_operating_hours(access, body.days)
    return RestaurantResponse.from_restaurant(restaurant, my_role=access.membership.value)


@router.put("/{restaurant_id}/categories", response_model=RestaurantResponse, summary="Set restaurant categories")
async def set_categories(
    restaurant_id: uuid.UUID,
    body: CatalogSelection,
    session: DbSession,
    user: User = MANAGE,
) -> RestaurantResponse:
    access = await _write(session, restaurant_id, user)
    restaurant = await RestaurantService(session).set_categories(access, body.ids)
    return RestaurantResponse.from_restaurant(restaurant, my_role=access.membership.value)


@router.put("/{restaurant_id}/cuisines", response_model=RestaurantResponse, summary="Set restaurant cuisines")
async def set_cuisines(
    restaurant_id: uuid.UUID,
    body: CatalogSelection,
    session: DbSession,
    user: User = MANAGE,
) -> RestaurantResponse:
    access = await _write(session, restaurant_id, user)
    restaurant = await RestaurantService(session).set_cuisines(access, body.ids)
    return RestaurantResponse.from_restaurant(restaurant, my_role=access.membership.value)


@router.patch(
    "/{restaurant_id}/availability",
    response_model=RestaurantResponse,
    summary="Start or stop accepting orders",
)
async def set_availability(
    restaurant_id: uuid.UUID,
    body: AvailabilityUpdate,
    session: DbSession,
    user: User = MANAGE,
) -> RestaurantResponse:
    access = await _write(session, restaurant_id, user)
    restaurant = await RestaurantService(session).set_availability(access, body.is_accepting_orders)
    return RestaurantResponse.from_restaurant(restaurant, my_role=access.membership.value)


def _label(restaurant: Restaurant, user: User, memberships: dict[uuid.UUID, str]) -> str:
    if restaurant.owner_user_id == user.id:
        return "owner"
    return memberships.get(restaurant.id, "staff")
