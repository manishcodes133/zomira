from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.permissions import PermissionCode
from app.modules.restaurants.constants import Membership
from app.modules.restaurants.models import Restaurant
from app.modules.restaurants.repository import RestaurantRepository
from app.modules.restaurant_staff.models import RestaurantStaff
from app.modules.users.models import User


@dataclass(frozen=True)
class RestaurantAccess:
    restaurant: Restaurant
    membership: Membership

    @property
    def can_manage(self) -> bool:
        return self.membership in (Membership.OWNER, Membership.MANAGER)


async def resolve_access(
    session: AsyncSession,
    restaurant_id,  # uuid.UUID
    user: User,
    *,
    write: bool = False,
    owner_only: bool = False,
    lock: bool = False,
) -> RestaurantAccess:
    """Decides what the user may do with one restaurant. This is the only place that enforces restaurant scope.

    - Non-members get 404 rather than 403, so restaurant IDs cannot be probed.
    - Platform administrators may read any restaurant but never write to it.
    - Writes need owner or manager. owner_only restricts an action to the owner (e.g. managing staff).
    """
    repo = RestaurantRepository(session)
    restaurant = await repo.get_by_id(restaurant_id, lock=lock)
    if restaurant is None:
        raise NotFoundError("Restaurant not found.")

    if restaurant.owner_user_id == user.id:
        return RestaurantAccess(restaurant, Membership.OWNER)

    membership: RestaurantStaff | None = await repo.get_membership(restaurant_id, user.id)
    if membership is not None:
        if owner_only or (write and membership.role != Membership.MANAGER):
            raise ForbiddenError("Your role at this restaurant does not allow this action.")
        return RestaurantAccess(restaurant, Membership(membership.role))

    if not write and not owner_only and PermissionCode.ADMIN_RESTAURANTS_REVIEW in user.permission_codes:
        return RestaurantAccess(restaurant, Membership.ADMIN)

    raise NotFoundError("Restaurant not found.")
