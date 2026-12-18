import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import RoleName
from app.modules.catalog.service import CatalogService
from app.modules.restaurants.access import RestaurantAccess
from app.modules.restaurants.constants import LEGAL_FIELDS, RestaurantStatus
from app.modules.restaurants.errors import (
    InvalidReferenceError,
    InvalidStatusTransitionError,
    RestaurantIncompleteError,
    RestaurantNotApprovedError,
)
from app.modules.restaurants.models import Restaurant, RestaurantOperatingHour
from app.modules.restaurants.repository import RestaurantRepository
from app.modules.restaurants.schemas import OperatingHours, RestaurantCreate, RestaurantUpdate
from app.modules.users.models import User
from app.modules.users.roles import grant_role
from app.shared.slugs import unique_suffix_slug
from app.shared.time import utc_now

# (current status, action) -> new status. Anything not listed is rejected.
TRANSITIONS: dict[tuple[RestaurantStatus, str], RestaurantStatus] = {
    (RestaurantStatus.DRAFT, "submit"): RestaurantStatus.PENDING_APPROVAL,
    (RestaurantStatus.REJECTED, "submit"): RestaurantStatus.PENDING_APPROVAL,
    (RestaurantStatus.PENDING_APPROVAL, "approve"): RestaurantStatus.APPROVED,
    (RestaurantStatus.PENDING_APPROVAL, "reject"): RestaurantStatus.REJECTED,
    (RestaurantStatus.APPROVED, "suspend"): RestaurantStatus.SUSPENDED,
    (RestaurantStatus.SUSPENDED, "reactivate"): RestaurantStatus.APPROVED,
    # Automatic: a change to legal details sends an approved restaurant back for review.
    (RestaurantStatus.APPROVED, "legal_change"): RestaurantStatus.PENDING_APPROVAL,
}


def apply_transition(restaurant: Restaurant, action: str) -> None:
    current = RestaurantStatus(restaurant.status)
    target = TRANSITIONS.get((current, action))
    if target is None:
        raise InvalidStatusTransitionError(current.value, action)
    restaurant.status = target.value


def missing_for_submission(restaurant: Restaurant) -> list[str]:
    """Fields that must be present before a restaurant can be reviewed. Empty list = ready."""
    missing: list[str] = []
    if not restaurant.description or len(restaurant.description.strip()) < 20:
        missing.append("description (at least 20 characters)")
    if not restaurant.fssai_license_number:
        missing.append("fssai_license_number")
    if not restaurant.categories:
        missing.append("categories")
    if not restaurant.cuisines:
        missing.append("cuisines")
    if {hour.day_of_week for hour in restaurant.operating_hours} != set(range(7)):
        missing.append("operating_hours (all 7 days)")
    return missing


class RestaurantService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = RestaurantRepository(session)

    async def create(self, owner: User, data: RestaurantCreate) -> Restaurant:
        restaurant = Restaurant(
            owner_user_id=owner.id,
            slug=unique_suffix_slug(data.name),
            status=RestaurantStatus.DRAFT.value,
            is_accepting_orders=False,
            currency="INR",
            **_column_values(data.model_dump()),
        )
        self._repo.add(restaurant)
        await self._session.flush()
        # The creator becomes a restaurant owner, so restaurant:manage and friends apply from the next request.
        await grant_role(self._session, owner.id, RoleName.RESTAURANT_OWNER)
        await self._session.commit()
        reloaded = await self._repo.get_by_id(restaurant.id)
        assert reloaded is not None
        return reloaded

    async def update(self, access: RestaurantAccess, data: RestaurantUpdate) -> Restaurant:
        restaurant = access.restaurant
        changes = data.model_dump(exclude_unset=True)
        legal_changed = False
        for field, value in changes.items():
            if field in ("latitude", "longitude") and value is not None:
                value = Decimal(str(value))
            if field in LEGAL_FIELDS and getattr(restaurant, field) != value:
                legal_changed = True
            setattr(restaurant, field, value)

        # Approved restaurants keep trading, but identity and legal changes need a fresh review.
        if legal_changed and restaurant.status == RestaurantStatus.APPROVED.value:
            apply_transition(restaurant, "legal_change")
            restaurant.submitted_at = utc_now()
        await self._session.commit()
        return restaurant

    async def submit(self, access: RestaurantAccess) -> Restaurant:
        restaurant = await self._lock(access)
        missing = missing_for_submission(restaurant)
        if missing:
            raise RestaurantIncompleteError(missing)
        apply_transition(restaurant, "submit")
        restaurant.submitted_at = utc_now()
        restaurant.rejection_reason = None
        await self._session.commit()
        return restaurant

    async def replace_operating_hours(self, access: RestaurantAccess, days: list[OperatingHours]) -> Restaurant:
        restaurant = access.restaurant
        restaurant.operating_hours.clear()  # delete-orphan removes the old rows
        await self._session.flush()
        restaurant.operating_hours.extend(
            RestaurantOperatingHour(
                day_of_week=day.day_of_week,
                is_closed=day.is_closed,
                opens_at=None if day.is_closed else day.opens_at,
                closes_at=None if day.is_closed else day.closes_at,
            )
            for day in days
        )
        await self._session.commit()
        return restaurant

    async def set_categories(self, access: RestaurantAccess, ids: list[uuid.UUID]) -> Restaurant:
        items = await CatalogService(self._session).get_active_by_ids("category", ids)
        if len(items) != len(ids):
            raise InvalidReferenceError("categories")
        access.restaurant.categories = list(items)
        await self._session.commit()
        return access.restaurant

    async def set_cuisines(self, access: RestaurantAccess, ids: list[uuid.UUID]) -> Restaurant:
        items = await CatalogService(self._session).get_active_by_ids("cuisine", ids)
        if len(items) != len(ids):
            raise InvalidReferenceError("cuisines")
        access.restaurant.cuisines = list(items)
        await self._session.commit()
        return access.restaurant

    async def set_availability(self, access: RestaurantAccess, accepting: bool) -> Restaurant:
        restaurant = access.restaurant
        if accepting and restaurant.status != RestaurantStatus.APPROVED.value:
            raise RestaurantNotApprovedError()
        restaurant.is_accepting_orders = accepting
        await self._session.commit()
        return restaurant

    async def list_mine(self, user: User, *, limit: int, offset: int) -> tuple[list[Restaurant], int]:
        return await self._repo.list_for_owner_or_staff(user.id, limit=limit, offset=offset)

    async def _lock(self, access: RestaurantAccess) -> Restaurant:
        """Re-reads the restaurant with a row lock, so two concurrent submits cannot both succeed."""
        locked = await self._repo.get_by_id(access.restaurant.id, lock=True)
        assert locked is not None
        return locked


def _column_values(values: dict) -> dict:
    """Converts API values to column types (latitude and longitude are stored as NUMERIC)."""
    converted = dict(values)
    for field in ("latitude", "longitude"):
        if converted.get(field) is not None:
            converted[field] = Decimal(str(converted[field]))
    return converted
