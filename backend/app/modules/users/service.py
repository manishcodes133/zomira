from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User
from app.modules.users.schemas import UpdateProfileRequest


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def update_profile(self, user: User, data: UpdateProfileRequest) -> User:
        # Only fields the client actually sent are changed.
        changes = data.model_dump(exclude_unset=True)
        if "full_name" in changes and changes["full_name"] is not None:
            user.full_name = changes["full_name"]
        if "phone" in changes:
            user.phone = changes["phone"]
        await self._session.commit()
        return user
