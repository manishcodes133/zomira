import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.models import UUIDPrimaryKeyMixin

MAX_EMAIL_ATTEMPTS = 5


class Notification(UUIDPrimaryKeyMixin, Base):
    """A message for one person, kept so it can be read later. Live delivery over WebSocket is a copy of this row."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(f"email_attempts BETWEEN 0 AND {MAX_EMAIL_ATTEMPTS}", name="email_attempts_range"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
        Index(
            "ix_notifications_email_pending",
            "created_at",
            postgresql_where=text("email_requested AND email_sent_at IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    data: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_requested: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    email_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))
