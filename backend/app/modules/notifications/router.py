import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.notifications.schemas import NotificationListOut, NotificationOut, ReadAllOut
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User
from app.realtime.outbox import commit_and_publish
from app.shared.clock import Now

router = APIRouter(prefix="/notifications", tags=["notifications"])

SIGNED_IN = Depends(require_permissions(PermissionCode.PROFILE_READ))


@router.get("", response_model=NotificationListOut, summary="My notifications, newest first")
async def list_notifications(
    session: DbSession, user: User = SIGNED_IN, limit: int = Query(default=20, ge=1, le=50)
) -> NotificationListOut:
    rows, unread = await NotificationService(session).list_for_user(user.id, limit)
    return NotificationListOut(items=[NotificationOut.model_validate(r, from_attributes=True) for r in rows], unread_count=unread)


@router.post("/{notification_id}/read", response_model=NotificationOut, summary="Mark one notification as read")
async def mark_read(notification_id: uuid.UUID, session: DbSession, user: User = SIGNED_IN, now: datetime = Now) -> NotificationOut:
    row = await NotificationService(session).mark_read(user.id, notification_id, now)
    await commit_and_publish(session)
    return NotificationOut.model_validate(row, from_attributes=True)


@router.post("/read-all", response_model=ReadAllOut, summary="Mark every notification as read")
async def mark_all_read(session: DbSession, user: User = SIGNED_IN, now: datetime = Now) -> ReadAllOut:
    updated = await NotificationService(session).mark_all_read(user.id, now)
    await commit_and_publish(session)
    return ReadAllOut(updated=updated)
