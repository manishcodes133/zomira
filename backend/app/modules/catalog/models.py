import sqlalchemy as sa
from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


class RestaurantCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin-managed restaurant classifications, e.g. 'Fine dining', 'Cloud kitchen'."""

    __tablename__ = "restaurant_categories"

    name: Mapped[str] = mapped_column(String(60), unique=True)
    slug: Mapped[str] = mapped_column(String(70), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=sa.true())


class Cuisine(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin-managed cuisines, e.g. 'North Indian', 'Chinese'."""

    __tablename__ = "cuisines"

    name: Mapped[str] = mapped_column(String(60), unique=True)
    slug: Mapped[str] = mapped_column(String(70), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=sa.true())
