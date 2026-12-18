import uuid
from datetime import datetime

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.discovery.repository import DiscoveryRepository
from app.modules.discovery.schemas import RestaurantCardOut, card_out
from app.modules.favourites.models import Favourite
from app.modules.users.models import User
from app.shared.pagination import Page


class FavouriteService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._discovery = DiscoveryRepository(session)

    async def list(self, user: User, *, now: datetime, limit: int, offset: int) -> Page[RestaurantCardOut]:
        restaurants, total = await self._discovery.favourite_restaurants(user.id, limit=limit, offset=offset)
        cards = [card_out(r, now, True) for r in restaurants]
        return Page[RestaurantCardOut](items=cards, total=total, limit=limit, offset=offset)

    async def add(self, user: User, restaurant_id: uuid.UUID) -> None:
        # Only restaurants visitors can see may be saved, so a suspended restaurant cannot be favourited.
        if await self._discovery.public_by_id(restaurant_id) is None:
            raise NotFoundError("Restaurant not found.")
        statement = (
            insert(Favourite)
            .values(user_id=user.id, restaurant_id=restaurant_id)
            .on_conflict_do_nothing(index_elements=["user_id", "restaurant_id"])
        )
        await self._session.execute(statement)
        await self._session.commit()

    async def remove(self, user: User, restaurant_id: uuid.UUID) -> None:
        # Removing something that is not saved is not an error, so repeated requests are safe.
        await self._session.execute(
            delete(Favourite).where(Favourite.user_id == user.id, Favourite.restaurant_id == restaurant_id)
        )
        await self._session.commit()
