"""Role grants used by other modules. Changes take effect on the user's next request."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import RoleName
from app.modules.auth.models import Role
from app.modules.users.models import user_roles
from app.shared.time import utc_now


async def _role_id(session: AsyncSession, name: RoleName) -> uuid.UUID:
    result = await session.execute(select(Role.id).where(Role.name == name))
    return result.scalar_one()


async def grant_role(session: AsyncSession, user_id: uuid.UUID, name: RoleName) -> None:
    role_id = await _role_id(session, name)
    await session.execute(
        pg_insert(user_roles)
        .values(user_id=user_id, role_id=role_id, assigned_at=utc_now())
        .on_conflict_do_nothing()
    )


async def revoke_role(session: AsyncSession, user_id: uuid.UUID, name: RoleName) -> None:
    role_id = await _role_id(session, name)
    await session.execute(delete(user_roles).where(user_roles.c.user_id == user_id, user_roles.c.role_id == role_id))
