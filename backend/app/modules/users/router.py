from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.users.models import User
from app.modules.users.schemas import UpdateProfileRequest, UserProfile
from app.modules.users.service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserProfile, summary="Get the signed-in user's profile")
async def get_my_profile(
    user: User = Depends(require_permissions(PermissionCode.PROFILE_READ)),
) -> UserProfile:
    return UserProfile.from_user(user)


@router.patch("/me", response_model=UserProfile, summary="Update the signed-in user's profile")
async def update_my_profile(
    body: UpdateProfileRequest,
    session: DbSession,
    user: User = Depends(require_permissions(PermissionCode.PROFILE_UPDATE)),
) -> UserProfile:
    updated = await UserService(session).update_profile(user, body)
    return UserProfile.from_user(updated)
