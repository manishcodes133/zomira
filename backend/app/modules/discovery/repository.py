import uuid
from dataclasses import dataclass, field
from datetime import datetime, time
from typing import Literal

from sqlalchemy import Select, and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.catalog.models import Cuisine, RestaurantCategory
from app.modules.favourites.models import Favourite
from app.modules.menus.models import MenuItem
from app.modules.restaurants.constants import RestaurantStatus
from app.modules.restaurants.models import (
    Restaurant,
    RestaurantOperatingHour,
    restaurant_category_links,
    restaurant_cuisine_links,
)

SortOrder = Literal["name", "prep_time", "price_low", "price_high"]


def escape_like(value: str) -> str:
    """Escapes LIKE wildcards so user input is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@dataclass(frozen=True)
class RestaurantFilters:
    q: str | None = None
    cuisine_slugs: list[str] = field(default_factory=list)
    category_slugs: list[str] = field(default_factory=list)
    prices: list[int] = field(default_factory=list)
    has_veg: bool = False
    open_now: bool = False
    now: datetime | None = None  # required when open_now is set


def _with_details(query):  # type: ignore[no-untyped-def]
    return query.options(
        selectinload(Restaurant.cuisines),
        selectinload(Restaurant.categories),
        selectinload(Restaurant.operating_hours),
    ).execution_options(populate_existing=True)


def _public() -> list:
    """Only approved restaurants are ever visible to visitors."""
    return [Restaurant.status == RestaurantStatus.APPROVED.value]


def _search_clause(q: str):  # type: ignore[no-untyped-def]
    pattern = f"%{escape_like(q)}%"
    dish = exists(
        select(MenuItem.id).where(
            MenuItem.restaurant_id == Restaurant.id,
            MenuItem.name.ilike(pattern, escape="\\"),
        )
    )
    cuisine = exists(
        select(restaurant_cuisine_links.c.restaurant_id)
        .join(Cuisine, Cuisine.id == restaurant_cuisine_links.c.cuisine_id)
        .where(
            restaurant_cuisine_links.c.restaurant_id == Restaurant.id,
            Cuisine.name.ilike(pattern, escape="\\"),
        )
    )
    category = exists(
        select(restaurant_category_links.c.restaurant_id)
        .join(RestaurantCategory, RestaurantCategory.id == restaurant_category_links.c.category_id)
        .where(
            restaurant_category_links.c.restaurant_id == Restaurant.id,
            RestaurantCategory.name.ilike(pattern, escape="\\"),
        )
    )
    return or_(Restaurant.name.ilike(pattern, escape="\\"), dish, cuisine, category)


def _filtered(filters: RestaurantFilters) -> list:
    clauses: list = _public()
    if filters.q:
        clauses.append(_search_clause(filters.q.strip()))
    if filters.cuisine_slugs:
        clauses.append(
            exists(
                select(restaurant_cuisine_links.c.restaurant_id)
                .join(Cuisine, Cuisine.id == restaurant_cuisine_links.c.cuisine_id)
                .where(
                    restaurant_cuisine_links.c.restaurant_id == Restaurant.id,
                    Cuisine.slug.in_(filters.cuisine_slugs),
                )
            )
        )
    if filters.category_slugs:
        clauses.append(
            exists(
                select(restaurant_category_links.c.restaurant_id)
                .join(RestaurantCategory, RestaurantCategory.id == restaurant_category_links.c.category_id)
                .where(
                    restaurant_category_links.c.restaurant_id == Restaurant.id,
                    RestaurantCategory.slug.in_(filters.category_slugs),
                )
            )
        )
    if filters.prices:
        clauses.append(Restaurant.price_category.in_(filters.prices))
    if filters.has_veg:
        clauses.append(
            exists(
                select(MenuItem.id).where(
                    MenuItem.restaurant_id == Restaurant.id,
                    MenuItem.food_type == "veg",
                    MenuItem.is_available.is_(True),
                )
            )
        )
    if filters.open_now:
        if filters.now is None:
            raise ValueError("open_now needs a reference time")
        hour = RestaurantOperatingHour
        moment: time = filters.now.time().replace(tzinfo=None)
        clauses.append(Restaurant.is_accepting_orders.is_(True))
        clauses.append(
            exists(
                select(hour.id).where(
                    and_(
                        hour.restaurant_id == Restaurant.id,
                        hour.day_of_week == filters.now.weekday(),
                        hour.is_closed.is_(False),
                        hour.opens_at <= moment,
                        hour.closes_at > moment,
                    )
                )
            )
        )
    return clauses


_ORDER = {
    "name": (Restaurant.name.asc(),),
    "prep_time": (Restaurant.avg_prep_time_minutes.asc(), Restaurant.name.asc()),
    "price_low": (Restaurant.price_category.asc(), Restaurant.name.asc()),
    "price_high": (Restaurant.price_category.desc(), Restaurant.name.asc()),
}


class DiscoveryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def search(
        self, filters: RestaurantFilters, sort: SortOrder, *, limit: int, offset: int
    ) -> tuple[list[Restaurant], int]:
        base = select(Restaurant).where(*_filtered(filters))
        total = (await self._session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
        rows = await self._session.execute(
            _with_details(base.order_by(*_ORDER[sort]).limit(limit).offset(offset))
        )
        return list(rows.scalars().unique().all()), int(total)

    async def public_by_slug(self, slug: str) -> Restaurant | None:
        result = await self._session.execute(
            _with_details(select(Restaurant).where(Restaurant.slug == slug, *_public()))
        )
        return result.scalar_one_or_none()

    async def public_by_id(self, restaurant_id: uuid.UUID) -> Restaurant | None:
        result = await self._session.execute(
            select(Restaurant).where(Restaurant.id == restaurant_id, *_public())
        )
        return result.scalar_one_or_none()

    async def newly_added(self, limit: int) -> list[Restaurant]:
        query = select(Restaurant).where(*_public()).order_by(Restaurant.reviewed_at.desc().nulls_last()).limit(limit)
        rows = await self._session.execute(_with_details(query))
        return list(rows.scalars().unique().all())

    async def open_now(self, now: datetime, limit: int) -> list[Restaurant]:
        filters = RestaurantFilters(open_now=True, now=now)
        rows = await self._session.execute(
            _with_details(select(Restaurant).where(*_filtered(filters)).order_by(*_ORDER["name"]).limit(limit))
        )
        return list(rows.scalars().unique().all())

    async def category_tiles(self) -> list[tuple[RestaurantCategory, int]]:
        return await self._tiles(
            RestaurantCategory, restaurant_category_links, RestaurantCategory.id == restaurant_category_links.c.category_id,
            restaurant_category_links.c.category_id,
        )

    async def cuisine_tiles(self) -> list[tuple[Cuisine, int]]:
        return await self._tiles(
            Cuisine, restaurant_cuisine_links, Cuisine.id == restaurant_cuisine_links.c.cuisine_id,
            restaurant_cuisine_links.c.cuisine_id,
        )

    async def _tiles(self, entity, link, join_on, link_key):  # type: ignore[no-untyped-def]
        """Active labels with the number of visible restaurants that use each one."""
        query = (
            select(entity, func.count(link.c.restaurant_id))
            .join(link, join_on)
            .join(Restaurant, Restaurant.id == link.c.restaurant_id)
            .where(*_public(), entity.is_active.is_(True))
            .group_by(entity.id)
            .order_by(func.count(link.c.restaurant_id).desc(), entity.name.asc())
        )
        rows = await self._session.execute(query)
        return [(row[0], int(row[1])) for row in rows.all()]

    async def favourites_of(self, user_id: uuid.UUID, restaurant_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        if not restaurant_ids:
            return set()
        result = await self._session.execute(
            select(Favourite.restaurant_id).where(
                Favourite.user_id == user_id, Favourite.restaurant_id.in_(restaurant_ids)
            )
        )
        return set(result.scalars().all())

    async def favourite_restaurants(
        self, user_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Restaurant], int]:
        """Saved restaurants that are still visible. A restaurant that is suspended drops out of the list."""
        base: Select = (
            select(Restaurant)
            .join(Favourite, Favourite.restaurant_id == Restaurant.id)
            .where(Favourite.user_id == user_id, *_public())
        )
        total = (await self._session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
        rows = await self._session.execute(
            _with_details(base.order_by(Favourite.created_at.desc()).limit(limit).offset(offset))
        )
        return list(rows.scalars().unique().all()), int(total)
