import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.models import AuditLog


def record_audit(
    session: AsyncSession,
    actor_user_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | str,
    details: dict | None = None,
) -> None:
    """Stages an audit entry in the caller's transaction, so it commits or rolls back with the change it describes."""
    session.add(
        AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            details=details or {},
        )
    )
