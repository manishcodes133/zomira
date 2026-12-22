import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.orders.constants import (
    ORDER_STATUS_VALUES,
    PaymentAttemptStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
)
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


def _in(values: tuple[str, ...] | list[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Order(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A placed order. Names, addresses, dish prices and totals are copied here at placement, so later menu or
    address edits never change what the customer agreed to pay."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(f"status IN ({_in(ORDER_STATUS_VALUES)})", name="status_valid"),
        CheckConstraint(
            f"payment_method IN ({_in([m.value for m in PaymentMethod])})", name="payment_method_valid"
        ),
        CheckConstraint(
            f"payment_status IN ({_in([s.value for s in PaymentStatus])})", name="payment_status_valid"
        ),
        CheckConstraint("subtotal >= 0 AND total >= 0", name="amounts_non_negative"),
        CheckConstraint("prep_delay_minutes BETWEEN 0 AND 120", name="prep_delay_range"),
        UniqueConstraint("user_id", "client_request_id", name="client_request_once"),
        Index("ix_orders_status_pending_expiry", "status", "pending_expires_at"),
    )

    order_number: Mapped[str] = mapped_column(String(16), unique=True)
    # Sent by the browser once per checkout attempt. A repeated request (double click, retry) returns the same order.
    client_request_id: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="RESTRICT"), index=True)
    restaurant_name: Mapped[str] = mapped_column(String(120))

    status: Mapped[str] = mapped_column(String(30), index=True)
    payment_method: Mapped[str] = mapped_column(String(10))
    payment_status: Mapped[str] = mapped_column(String(20))
    # Set when the order is opened for online payment. Unpaid orders past this time are closed by the timeout.
    pending_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    placed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # True once the reserved dishes and coupon redemption have been released. Guards against releasing twice.
    stock_released: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    cancellation_reason: Mapped[str | None] = mapped_column(String(200))
    # Minutes the restaurant has added to the preparation time, cumulative. Shown to the customer.
    prep_delay_minutes: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))

    recipient_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    line1: Mapped[str] = mapped_column(String(200))
    line2: Mapped[str | None] = mapped_column(String(200))
    landmark: Mapped[str | None] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(80))
    postal_code: Mapped[str] = mapped_column(String(6))

    coupon_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("coupons.id", ondelete="SET NULL"))
    coupon_code: Mapped[str | None] = mapped_column(String(32))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    discount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    tax_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    tax: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), default="INR")

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.created_at", lazy="raise"
    )
    history: Mapped[list["OrderStatusHistory"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderStatusHistory.created_at", lazy="raise"
    )
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="Payment.created_at", lazy="raise"
    )
    refunds: Mapped[list["Refund"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="Refund.created_at", lazy="raise"
    )


class OrderItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("quantity BETWEEN 1 AND 20", name="quantity_range"),)

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    # Kept for reporting and reorder links. The snapshot columns below are what the order shows.
    menu_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("menu_items.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(120))
    food_type: Mapped[str] = mapped_column(String(10))
    variant_name: Mapped[str | None] = mapped_column(String(60))
    variant_price_delta: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # [{"name": "...", "price": "..."}]
    addons: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    quantity: Mapped[int] = mapped_column(SmallInteger)
    line_total: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    order: Mapped[Order] = relationship(back_populates="items", lazy="raise")


class OrderStatusHistory(UUIDPrimaryKeyMixin, Base):
    """Append-only record of every status change, who requested it, and when."""

    __tablename__ = "order_status_history"

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30))
    actor: Mapped[str] = mapped_column(String(20))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    order: Mapped[Order] = relationship(back_populates="history", lazy="raise")


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One payment attempt. An order can have several (a failed attempt can be retried)."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(f"status IN ({_in([s.value for s in PaymentAttemptStatus])})", name="status_valid"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    provider_order_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    provider_payment_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[str] = mapped_column(String(20))
    failure_reason: Mapped[str | None] = mapped_column(String(200))

    order: Mapped[Order] = relationship(back_populates="payments", lazy="raise")


class PaymentWebhookEvent(Base):
    """Every verified gateway event, stored once. The unique event id makes redelivery a no-op."""

    __tablename__ = "payment_webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(20))
    event_id: Mapped[str] = mapped_column(String(100), unique=True)
    event_type: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSONB)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Refund(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint(f"status IN ({_in([s.value for s in RefundStatus])})", name="status_valid"),
        CheckConstraint("amount > 0", name="amount_positive"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    provider_refund_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(20), default=RefundStatus.PENDING.value)
    reason: Mapped[str] = mapped_column(String(200))
    failure_reason: Mapped[str | None] = mapped_column(Text)

    order: Mapped[Order] = relationship(back_populates="refunds", lazy="raise")
