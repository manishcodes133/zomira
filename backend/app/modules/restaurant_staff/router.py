import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, status
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, EmailStr

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.restaurant_staff.models import RestaurantStaff
from app.modules.restaurant_staff.service import StaffService
from app.modules.restaurants.access import resolve_access
from app.modules.restaurants.constants import Membership
from app.modules.users.models import User

router = APIRouter(prefix="/restaurants/{restaurant_id}/staff", tags=["restaurant staff"])

VIEW = Depends(require_permissions(PermissionCode.RESTAURANT_VIEW))
MANAGE = Depends(require_permissions(PermissionCode.RESTAURANT_MANAGE))

# Only these can be granted. Ownership is never assigned through the team endpoints.
GrantableRole = Literal["manager", "staff"]


class StaffInvite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    role: GrantableRole = "staff"


class StaffRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: GrantableRole


class StaffMember(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    role: str
    added_at: datetime

    @classmethod
    def from_membership(cls, membership: RestaurantStaff) -> "StaffMember":
        return cls(
            user_id=membership.user_id,
            full_name=membership.user.full_name,
            email=membership.user.email,
            role=membership.role,
            added_at=membership.created_at,
        )


@router.get("", response_model=list[StaffMember], summary="List the team")
async def list_staff(
    restaurant_id: uuid.UUID,
    session: DbSession,
    user: User = VIEW,
) -> list[StaffMember]:
    access = await resolve_access(session, restaurant_id, user)
    members = await StaffService(session).list_members(access.restaurant)
    return [StaffMember.from_membership(m) for m in members]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=StaffMember, summary="Add a team member (owner only)")
async def invite_staff(
    restaurant_id: uuid.UUID,
    body: StaffInvite,
    session: DbSession,
    user: User = MANAGE,
) -> StaffMember:
    access = await resolve_access(session, restaurant_id, user, owner_only=True)
    membership = await StaffService(session).invite(access.restaurant, body.email, Membership(body.role))
    return StaffMember.from_membership(membership)


@router.patch("/{member_user_id}", response_model=StaffMember, summary="Change a team member's role (owner only)")
async def change_staff_role(
    restaurant_id: uuid.UUID,
    member_user_id: uuid.UUID,
    body: StaffRoleUpdate,
    session: DbSession,
    user: User = MANAGE,
) -> StaffMember:
    access = await resolve_access(session, restaurant_id, user, owner_only=True)
    membership = await StaffService(session).change_role(access.restaurant, member_user_id, Membership(body.role))
    return StaffMember.from_membership(membership)


@router.delete("/{member_user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a team member (owner only)")
async def remove_staff(
    restaurant_id: uuid.UUID,
    member_user_id: uuid.UUID,
    session: DbSession,
    user: User = MANAGE,
) -> Response:
    access = await resolve_access(session, restaurant_id, user, owner_only=True)
    await StaffService(session).remove(access.restaurant, member_user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
