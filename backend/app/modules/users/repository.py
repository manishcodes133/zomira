import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.auth.models import Role
from app.modules.users.models import User


def _user_with_access_query():
    """Loads roles and permissions in a fixed number of queries (no N+1).

    populate_existing refreshes already-loaded objects, so a re-read after a flush sees current permissions.
    """
    return (
        select(User)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .execution_options(populate_existing=True)
    )


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self._session.execute(_user_with_access_query().where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email_for_update(self, email: str) -> User | None:
        """Row-locks the user so concurrent login attempts update the failure counter safely."""
        result = await self._session.execute(
            _user_with_access_query().where(User.email == email).with_for_update(of=User)
        )
        return result.scalar_one_or_none()

    async def find_by_email(self, email: str) -> User | None:
        """Plain lookup without role data. Use get_by_id when permissions are needed."""
        result = await self._session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def email_exists(self, email: str) -> bool:
        result = await self._session.execute(select(User.id).where(User.email == email))
        return result.first() is not None

    def add(self, user: User) -> None:
        self._session.add(user)
