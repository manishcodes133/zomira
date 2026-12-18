import uuid
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.restaurants.constants import RestaurantStatus
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin

_STATUS_VALUES = ", ".join(f"'{status.value}'" for status in RestaurantStatus)

restaurant_category_links = Table(
    "restaurant_category_links",
    Base.metadata,
    Column("restaurant_id", ForeignKey("restaurants.id", ondelete="CASCADE"), primary_key=True),
    Column("category_id", ForeignKey("restaurant_categories.id", ondelete="CASCADE"), primary_key=True),
)

restaurant_cuisine_links = Table(
    "restaurant_cuisine_links",
    Base.metadata,
    Column("restaurant_id", ForeignKey("restaurants.id", ondelete="CASCADE"), primary_key=True),
    Column("cuisine_id", ForeignKey("cuisines.id", ondelete="CASCADE"), primary_key=True),
)


class Restaurant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint(f"status IN ({_STATUS_VALUES})", name="status_valid"),
        CheckConstraint("price_category BETWEEN 1 AND 4", name="price_category_range"),
        CheckConstraint("avg_prep_time_minutes BETWEEN 5 AND 180", name="prep_time_range"),
        CheckConstraint("min_order_amount >= 0", name="min_order_non_negative"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    slug: Mapped[str] = mapped_column(String(140), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(320))

    address_line1: Mapped[str] = mapped_column(String(200))
    address_line2: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(100))
    postal_code: Mapped[str] = mapped_column(String(6))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))

    fssai_license_number: Mapped[str | None] = mapped_column(String(14))
    gst_number: Mapped[str | None] = mapped_column(String(15))

    price_category: Mapped[int] = mapped_column(SmallInteger, default=2)
    avg_prep_time_minutes: Mapped[int] = mapped_column(Integer, default=30)
    min_order_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="INR")

    status: Mapped[str] = mapped_column(String(30), default=RestaurantStatus.DRAFT.value, index=True)
    is_accepting_orders: Mapped[bool] = mapped_column(Boolean, default=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    # lazy="raise": every load is explicit (see repository), so N+1 queries cannot creep in.
    categories: Mapped[list["RestaurantCategory"]] = relationship(  # noqa: F821 - resolved by registry
        secondary=restaurant_category_links, lazy="raise"
    )
    cuisines: Mapped[list["Cuisine"]] = relationship(  # noqa: F821
        secondary=restaurant_cuisine_links, lazy="raise"
    )
    operating_hours: Mapped[list["RestaurantOperatingHour"]] = relationship(
        back_populates="restaurant",
        cascade="all, delete-orphan",
        order_by="RestaurantOperatingHour.day_of_week",
        lazy="raise",
    )


class RestaurantOperatingHour(UUIDPrimaryKeyMixin, Base):
    """One row per weekday (0 = Monday). Closing time must be after opening time; overnight hours are not supported yet."""

    __tablename__ = "restaurant_operating_hours"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "day_of_week", name="restaurant_day"),
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="day_range"),
    )

    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"))
    day_of_week: Mapped[int] = mapped_column(SmallInteger)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False)
    opens_at: Mapped[time | None] = mapped_column(Time)
    closes_at: Mapped[time | None] = mapped_column(Time)

    restaurant: Mapped[Restaurant] = relationship(back_populates="operating_hours", lazy="raise")
