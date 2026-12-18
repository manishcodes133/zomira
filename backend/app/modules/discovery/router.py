from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query
from pydantic import Field

from app.api.deps import DbSession, OptionalUser
from app.integrations.storage import StorageDep
from app.modules.discovery.repository import RestaurantFilters
from app.modules.discovery.schemas import HomeOut, RestaurantCardOut, RestaurantDetailOut
from app.modules.discovery.service import DiscoveryService
from app.shared.clock import Now
from app.shared.pagination import Page, PageParams

# Public: no sign-in needed. Signed-in customers additionally get their own favourite flags.
router = APIRouter(prefix="/public", tags=["discovery"])

MAX_FILTER_VALUES = 10
PriceCategory = Annotated[int, Field(ge=1, le=4)]


@router.get("/home", response_model=HomeOut, summary="Homepage sections: categories, cuisines, open now, newly added")
async def home(session: DbSession, storage: StorageDep, user: OptionalUser, now: datetime = Now) -> HomeOut:
    return await DiscoveryService(session, storage).home(user=user, now=now)


@router.get("/restaurants", response_model=Page[RestaurantCardOut], summary="Search and filter approved restaurants")
async def list_restaurants(
    session: DbSession,
    storage: StorageDep,
    user: OptionalUser,
    now: datetime = Now,
    page: PageParams = Depends(),
    q: Annotated[str | None, Query(max_length=100, description="Matches restaurant, dish, cuisine or category names")] = None,
    cuisine: Annotated[list[str], Query(max_length=MAX_FILTER_VALUES, description="Cuisine slugs")] = [],  # noqa: B006
    category: Annotated[list[str], Query(max_length=MAX_FILTER_VALUES, description="Category slugs")] = [],  # noqa: B006
    price: Annotated[list[PriceCategory], Query(max_length=4, description="Price categories 1 to 4")] = [],  # noqa: B006
    has_veg: bool = False,
    open_now: bool = False,
    sort: Literal["name", "prep_time", "price_low", "price_high"] = "name",
) -> Page[RestaurantCardOut]:
    filters = RestaurantFilters(
        q=q.strip() if q and q.strip() else None,
        cuisine_slugs=cuisine,
        category_slugs=category,
        prices=price,
        has_veg=has_veg,
        open_now=open_now,
        now=now,
    )
    return await DiscoveryService(session, storage).search(
        filters, sort, now=now, limit=page.limit, offset=page.offset, user=user
    )


@router.get("/restaurants/{slug}", response_model=RestaurantDetailOut, summary="Restaurant page with hours and menu")
async def restaurant_detail(
    session: DbSession,
    storage: StorageDep,
    user: OptionalUser,
    slug: Annotated[str, Path(min_length=1, max_length=140)],
    now: datetime = Now,
) -> RestaurantDetailOut:
    return await DiscoveryService(session, storage).detail(slug, user=user, now=now)
