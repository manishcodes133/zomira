import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.permissions import RoleName
from app.modules.restaurant_staff.models import RestaurantStaff
from app.modules.restaurant_staff.repository import StaffRepository
from app.modules.restaurants.constants import Membership
from app.modules.restaurants.models import Restaurant
from app.modules.users.repository import UserRepository
from app.modules.users.roles import grant_role, revoke_role


class StaffService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._staff = StaffRepository(session)
        self._users = UserRepository(session)

    async def list_members(self, restaurant: Restaurant) -> list[RestaurantStaff]:
        return await self._staff.list_for_restaurant(restaurant.id)

    async def invite(self, restaurant: Restaurant, email: str, role: Membership) -> RestaurantStaff:
        """Adds an existing ZOMIRA account to the restaurant.

        Returns 404 when no account exists for the email. That reveals whether an address is registered to the
        owner doing the invite. This is an accepted trade-off for a usable invite flow, and it is audited.
        """
        user = await self._users.find_by_email(email.lower())
        if user is None:
            raise NotFoundError("No ZOMIRA account exists for this email. Ask them to sign up first.")
        if user.id == restaurant.owner_user_id:
            raise ConflictError("The owner is already part of this restaurant.", code="already_owner")
        if await self._staff.get(restaurant.id, user.id) is not None:
            raise ConflictError("This person is already on the team.", code="already_staff")

        membership = RestaurantStaff(restaurant_id=restaurant.id, user_id=user.id, role=role.value)
        self._staff.add(membership)
        await grant_role(self._session, user.id, RoleName.RESTAURANT_STAFF)
        await self._session.commit()
        loaded = await self._staff.get(restaurant.id, user.id)
        assert loaded is not None
        return loaded

    async def change_role(self, restaurant: Restaurant, user_id: uuid.UUID, role: Membership) -> RestaurantStaff:
        membership = await self._require_member(restaurant, user_id)
        membership.role = role.value
        await self._session.commit()
        return membership

    async def remove(self, restaurant: Restaurant, user_id: uuid.UUID) -> None:
        membership = await self._require_member(restaurant, user_id)
        await self._staff.delete(membership)
        # Drop the staff role only if the person has no other restaurant to work at.
        if await self._staff.count_for_user(user_id) == 0:
            await revoke_role(self._session, user_id, RoleName.RESTAURANT_STAFF)
        await self._session.commit()

    async def _require_member(self, restaurant: Restaurant, user_id: uuid.UUID) -> RestaurantStaff:
        membership = await self._staff.get(restaurant.id, user_id)
        if membership is None:
            raise NotFoundError("Team member not found.")
        return membership
