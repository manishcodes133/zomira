import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.restaurant_staff.models import RestaurantStaff


class StaffRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, restaurant_id: uuid.UUID, user_id: uuid.UUID) -> RestaurantStaff | None:
        result = await self._session.execute(
            select(RestaurantStaff)
            .options(selectinload(RestaurantStaff.user))
            .where(RestaurantStaff.restaurant_id == restaurant_id, RestaurantStaff.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_for_restaurant(self, restaurant_id: uuid.UUID) -> list[RestaurantStaff]:
        result = await self._session.execute(
            select(RestaurantStaff)
            .options(selectinload(RestaurantStaff.user))
            .where(RestaurantStaff.restaurant_id == restaurant_id)
            .order_by(RestaurantStaff.created_at)
        )
        return list(result.scalars().all())

    async def memberships_for_user(self, user_id: uuid.UUID) -> dict[uuid.UUID, str]:
        """Map of restaurant_id -> staff role for one user. Used to label a user's restaurant list in one query."""
        result = await self._session.execute(
            select(RestaurantStaff.restaurant_id, RestaurantStaff.role).where(RestaurantStaff.user_id == user_id)
        )
        return {row.restaurant_id: row.role for row in result}

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(RestaurantStaff).where(RestaurantStaff.user_id == user_id)
        )
        return int(result.scalar_one())

    async def delete(self, membership: RestaurantStaff) -> None:
        await self._session.execute(delete(RestaurantStaff).where(RestaurantStaff.id == membership.id))

    def add(self, membership: RestaurantStaff) -> None:
        self._session.add(membership)
