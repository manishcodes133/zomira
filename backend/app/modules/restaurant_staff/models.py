import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.users.models import User
from app.shared.models import UUIDPrimaryKeyMixin
from app.shared.time import utc_now


class RestaurantStaff(UUIDPrimaryKeyMixin, Base):
    """A non-owner member of a restaurant. The owner is recorded on restaurants.owner_user_id instead."""

    __tablename__ = "restaurant_staff"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "user_id", name="restaurant_user"),
        CheckConstraint("role IN ('manager', 'staff')", name="role_valid"),
    )

    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped[User] = relationship(lazy="raise")
