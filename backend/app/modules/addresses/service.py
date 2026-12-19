import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.addresses.models import UserAddress
from app.modules.addresses.schemas import AddressIn, AddressOut, AddressPatch
from app.modules.users.models import User

MAX_ADDRESSES_PER_USER = 10


class AddressService:
    """A customer's saved delivery addresses. Every lookup is scoped to the signed-in customer."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(self, user: User) -> list[AddressOut]:
        result = await self._session.execute(
            select(UserAddress)
            .where(UserAddress.user_id == user.id)
            .order_by(UserAddress.is_default.desc(), UserAddress.created_at)
        )
        return [AddressOut.model_validate(address) for address in result.scalars().all()]

    async def create(self, user: User, body: AddressIn) -> AddressOut:
        count = await self._session.execute(
            select(func.count()).select_from(UserAddress).where(UserAddress.user_id == user.id)
        )
        existing = int(count.scalar_one())
        if existing >= MAX_ADDRESSES_PER_USER:
            raise ConflictError(
                f"You can save up to {MAX_ADDRESSES_PER_USER} addresses. Delete one to add another.",
                code="address_limit_reached",
            )

        # The first address is the default automatically.
        is_default = body.is_default or existing == 0
        if is_default:
            await self._clear_default(user.id)
        address = UserAddress(**body.model_dump(exclude={"is_default"}), user_id=user.id, is_default=is_default)
        self._session.add(address)
        await self._session.commit()
        return AddressOut.model_validate(address)

    async def update(self, user: User, address_id: uuid.UUID, body: AddressPatch) -> AddressOut:
        address = await self._owned(user, address_id)
        changes = body.model_dump(exclude_unset=True)
        if changes.get("is_default") is True:
            await self._clear_default(user.id)
        for field, value in changes.items():
            if field == "is_default":
                if value is not None:  # null is rejected by the schema; this keeps the flag as it was
                    address.is_default = value
            else:
                setattr(address, field, value)
        await self._session.commit()
        return AddressOut.model_validate(address)

    async def delete(self, user: User, address_id: uuid.UUID) -> None:
        address = await self._owned(user, address_id)
        await self._session.delete(address)
        await self._session.commit()

    async def _owned(self, user: User, address_id: uuid.UUID) -> UserAddress:
        result = await self._session.execute(
            select(UserAddress)
            .where(UserAddress.id == address_id, UserAddress.user_id == user.id)
            .execution_options(populate_existing=True)
        )
        address = result.scalar_one_or_none()
        if address is None:
            raise NotFoundError("Address not found.")
        return address

    async def _clear_default(self, user_id: uuid.UUID) -> None:
        # Runs before the new default is written, so the partial unique index never sees two defaults.
        await self._session.execute(
            update(UserAddress).where(UserAddress.user_id == user_id, UserAddress.is_default.is_(True)).values(is_default=False)
        )
