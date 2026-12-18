import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.restaurant_staff.models import RestaurantStaff
from app.modules.restaurants.models import Restaurant


def _with_details(query):  # type: ignore[no-untyped-def]
    """Loads every collection the API returns in one query each, never one per row."""
    return query.options(
        selectinload(Restaurant.categories),
        selectinload(Restaurant.cuisines),
        selectinload(Restaurant.operating_hours),
    ).execution_options(populate_existing=True)


class RestaurantRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, restaurant_id: uuid.UUID, *, lock: bool = False) -> Restaurant | None:
        query = _with_details(select(Restaurant).where(Restaurant.id == restaurant_id))
        if lock:
            query = query.with_for_update(of=Restaurant)
        result = await self._session.execute(query)
        return result.scalar_one_or_none()

    async def list_for_owner_or_staff(self, user_id: uuid.UUID, *, limit: int, offset: int) -> tuple[list[Restaurant], int]:
        membership_ids = select(RestaurantStaff.restaurant_id).where(RestaurantStaff.user_id == user_id)
        base = select(Restaurant).where(
            or_(Restaurant.owner_user_id == user_id, Restaurant.id.in_(membership_ids))
        )
        return await self._paged(base.order_by(Restaurant.created_at.desc()), limit=limit, offset=offset)

    async def list_for_review(self, status: str | None, *, limit: int, offset: int) -> tuple[list[Restaurant], int]:
        base = select(Restaurant)
        if status is not None:
            base = base.where(Restaurant.status == status)
        # Oldest submissions first, so the review queue is first-in, first-out.
        ordered = base.order_by(Restaurant.submitted_at.asc().nulls_last(), Restaurant.created_at.asc())
        return await self._paged(ordered, limit=limit, offset=offset)

    async def _paged(self, query, *, limit: int, offset: int) -> tuple[list[Restaurant], int]:  # type: ignore[no-untyped-def]
        total = (await self._session.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
        rows = await self._session.execute(_with_details(query).limit(limit).offset(offset))
        return list(rows.scalars().unique().all()), int(total)

    async def get_membership(self, restaurant_id: uuid.UUID, user_id: uuid.UUID) -> RestaurantStaff | None:
        result = await self._session.execute(
            select(RestaurantStaff).where(
                RestaurantStaff.restaurant_id == restaurant_id,
                RestaurantStaff.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    def add(self, restaurant: Restaurant) -> None:
        self._session.add(restaurant)
