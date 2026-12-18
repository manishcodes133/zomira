import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.integrations.storage.base import ObjectStorage
from app.modules.discovery.repository import DiscoveryRepository, RestaurantFilters, SortOrder
from app.modules.discovery.schemas import (
    CategoryTileOut,
    HomeOut,
    HoursOut,
    RestaurantCardOut,
    RestaurantDetailOut,
    card_out,
    chips,
    hhmm,
)
from app.modules.menus.service import MenuService
from app.modules.restaurants.models import Restaurant
from app.modules.users.models import User
from app.shared.pagination import Page

HOME_SECTION_SIZE = 8


class DiscoveryService:
    """Read-only, public views of approved restaurants. Visitors and signed-in customers both use these."""

    def __init__(self, session: AsyncSession, storage: ObjectStorage) -> None:
        self._session = session
        self._repo = DiscoveryRepository(session)
        self._menus = MenuService(session, storage)

    async def search(
        self,
        filters: RestaurantFilters,
        sort: SortOrder,
        *,
        now: datetime,
        limit: int,
        offset: int,
        user: User | None,
    ) -> Page[RestaurantCardOut]:
        restaurants, total = await self._repo.search(filters, sort, limit=limit, offset=offset)
        favourites = await self._favourites(user, restaurants)
        cards = [card_out(r, now, self._flag(favourites, r, user)) for r in restaurants]
        return Page[RestaurantCardOut](items=cards, total=total, limit=limit, offset=offset)

    async def detail(self, slug: str, *, user: User | None, now: datetime) -> RestaurantDetailOut:
        restaurant = await self._repo.public_by_slug(slug)
        if restaurant is None:
            raise NotFoundError("Restaurant not found.")
        favourites = await self._favourites(user, [restaurant])
        card = card_out(restaurant, now, self._flag(favourites, restaurant, user))
        menu = await self._menus.public_tree(restaurant.id)
        return RestaurantDetailOut(
            **card.model_dump(),
            description=restaurant.description,
            phone=restaurant.phone,
            address_line1=restaurant.address_line1,
            address_line2=restaurant.address_line2,
            state=restaurant.state,
            postal_code=restaurant.postal_code,
            categories=chips(restaurant.categories),
            operating_hours=[
                HoursOut(
                    day_of_week=hour.day_of_week,
                    is_closed=hour.is_closed,
                    opens_at=hhmm(hour.opens_at),
                    closes_at=hhmm(hour.closes_at),
                )
                for hour in restaurant.operating_hours
            ],
            menu=menu,
        )

    async def home(self, *, user: User | None, now: datetime) -> HomeOut:
        categories = await self._repo.category_tiles()
        cuisines = await self._repo.cuisine_tiles()
        open_now = await self._repo.open_now(now, HOME_SECTION_SIZE)
        newest = await self._repo.newly_added(HOME_SECTION_SIZE)

        shown = {r.id: r for r in open_now + newest}
        favourites = await self._favourites(user, list(shown.values()))
        return HomeOut(
            categories=[
                CategoryTileOut(id=c.id, name=c.name, slug=c.slug, restaurant_count=n) for c, n in categories
            ],
            cuisines=[CategoryTileOut(id=c.id, name=c.name, slug=c.slug, restaurant_count=n) for c, n in cuisines],
            open_now=[card_out(r, now, self._flag(favourites, r, user)) for r in open_now],
            newly_added=[card_out(r, now, self._flag(favourites, r, user)) for r in newest],
        )

    # ---- helpers --------------------------------------------------------------

    async def _favourites(self, user: User | None, restaurants: list[Restaurant]) -> set[uuid.UUID] | None:
        if user is None:
            return None
        return await self._repo.favourites_of(user.id, [r.id for r in restaurants])

    @staticmethod
    def _flag(favourites: set[uuid.UUID] | None, restaurant: Restaurant, user: User | None) -> bool | None:
        if user is None or favourites is None:
            return None
        return restaurant.id in favourites
