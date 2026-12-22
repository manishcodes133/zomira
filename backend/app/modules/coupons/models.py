import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin

DISCOUNT_TYPES = ("percent", "flat")


class Coupon(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A discount code. restaurant_id NULL means the coupon works at every restaurant.

    Created directly in the database until the admin coupon screens arrive in Phase 11.
    usage_limit NULL means unlimited. redemption_count is incremented when an order is placed with the coupon and
    decremented again if that order is released (cancelled, rejected, or its payment failed).
    """

    __tablename__ = "coupons"
    __table_args__ = (
        CheckConstraint("code = upper(code)", name="code_uppercase"),
        CheckConstraint(f"discount_type IN ('{DISCOUNT_TYPES[0]}', '{DISCOUNT_TYPES[1]}')", name="discount_type_valid"),
        CheckConstraint("value > 0", name="value_positive"),
        CheckConstraint("discount_type <> 'percent' OR value <= 100", name="percent_at_most_100"),
        CheckConstraint("max_discount IS NULL OR max_discount > 0", name="max_discount_positive"),
        CheckConstraint("min_order_amount >= 0", name="min_order_non_negative"),
        CheckConstraint("starts_at IS NULL OR ends_at IS NULL OR starts_at < ends_at", name="window_ordered"),
        CheckConstraint("usage_limit IS NULL OR usage_limit > 0", name="usage_limit_positive"),
        CheckConstraint("redemption_count >= 0", name="redemption_count_non_negative"),
        CheckConstraint(
            "usage_limit IS NULL OR redemption_count <= usage_limit", name="redemptions_within_limit"
        ),
    )

    code: Mapped[str] = mapped_column(String(32), unique=True)
    description: Mapped[str | None] = mapped_column(String(200))
    discount_type: Mapped[str] = mapped_column(String(10))
    value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    max_discount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    min_order_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    restaurant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), index=True
    )
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    usage_limit: Mapped[int | None] = mapped_column(Integer)
    redemption_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
