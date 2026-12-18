import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.admin.service import record_audit
from app.modules.restaurants.models import Restaurant
from app.modules.restaurants.repository import RestaurantRepository
from app.modules.restaurants.service import apply_transition
from app.modules.users.models import User
from app.shared.time import utc_now


class RestaurantReviewService:
    """Platform-side decisions on restaurant registrations. Every decision is audited."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = RestaurantRepository(session)

    async def list_for_review(self, status: str | None, *, limit: int, offset: int) -> tuple[list[Restaurant], int]:
        return await self._repo.list_for_review(status, limit=limit, offset=offset)

    async def approve(self, restaurant_id: uuid.UUID, admin: User) -> Restaurant:
        restaurant = await self._locked(restaurant_id)
        apply_transition(restaurant, "approve")
        restaurant.reviewed_at = utc_now()
        restaurant.reviewed_by_user_id = admin.id
        restaurant.rejection_reason = None
        record_audit(self._session, admin.id, "restaurant.approve", "restaurant", restaurant.id)
        await self._session.commit()
        return restaurant

    async def reject(self, restaurant_id: uuid.UUID, admin: User, reason: str) -> Restaurant:
        restaurant = await self._locked(restaurant_id)
        apply_transition(restaurant, "reject")
        restaurant.reviewed_at = utc_now()
        restaurant.reviewed_by_user_id = admin.id
        restaurant.rejection_reason = reason
        restaurant.is_accepting_orders = False
        record_audit(self._session, admin.id, "restaurant.reject", "restaurant", restaurant.id, {"reason": reason})
        await self._session.commit()
        return restaurant

    async def suspend(self, restaurant_id: uuid.UUID, admin: User, reason: str) -> Restaurant:
        restaurant = await self._locked(restaurant_id)
        apply_transition(restaurant, "suspend")
        restaurant.reviewed_at = utc_now()
        restaurant.reviewed_by_user_id = admin.id
        restaurant.rejection_reason = reason
        restaurant.is_accepting_orders = False
        record_audit(self._session, admin.id, "restaurant.suspend", "restaurant", restaurant.id, {"reason": reason})
        await self._session.commit()
        return restaurant

    async def reactivate(self, restaurant_id: uuid.UUID, admin: User) -> Restaurant:
        restaurant = await self._locked(restaurant_id)
        apply_transition(restaurant, "reactivate")
        restaurant.reviewed_at = utc_now()
        restaurant.reviewed_by_user_id = admin.id
        restaurant.rejection_reason = None
        record_audit(self._session, admin.id, "restaurant.reactivate", "restaurant", restaurant.id)
        await self._session.commit()
        return restaurant

    async def _locked(self, restaurant_id: uuid.UUID) -> Restaurant:
        restaurant = await self._repo.get_by_id(restaurant_id, lock=True)
        if restaurant is None:
            raise NotFoundError("Restaurant not found.")
        return restaurant
