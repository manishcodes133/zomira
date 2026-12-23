import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


# Dashboard and analytics

class DayPointOut(BaseModel):
    date: date
    orders: int
    revenue: Decimal
    commission: Decimal


class TopRestaurantOut(BaseModel):
    restaurant_id: uuid.UUID
    name: str
    orders: int
    revenue: Decimal
    commission: Decimal


class DashboardOut(BaseModel):
    days: int
    customers: int
    approved_restaurants: int
    pending_restaurant_reviews: int
    approved_delivery_partners: int
    pending_delivery_applications: int
    orders: int
    revenue: Decimal
    commission: Decimal
    open_orders: int
    open_deliveries: int
    failed_payments: int
    pending_refunds: int
    daily: list[DayPointOut]
    top_restaurants: list[TopRestaurantOut]


# Users

class UserAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    is_active: bool
    roles: list[str]
    created_at: datetime


class UserSuspendIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


# Coupons

class CouponIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    code: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    description: str | None = Field(default=None, max_length=200)
    discount_type: Literal["percent", "flat"]
    value: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    max_discount: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    min_order_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=10, decimal_places=2)
    restaurant_id: uuid.UUID | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    usage_limit: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _check(self) -> "CouponIn":
        if self.discount_type == "percent" and self.value > 100:
            raise ValueError("A percentage coupon cannot exceed 100.")
        if self.starts_at and self.ends_at and self.starts_at >= self.ends_at:
            raise ValueError("The coupon must end after it starts.")
        return self


class CouponPatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None
    ends_at: datetime | None = None
    usage_limit: int | None = Field(default=None, gt=0)


class CouponAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    description: str | None
    discount_type: str
    value: Decimal
    max_discount: Decimal | None
    min_order_amount: Decimal
    restaurant_id: uuid.UUID | None
    starts_at: datetime | None
    ends_at: datetime | None
    is_active: bool
    usage_limit: int | None
    redemption_count: int


# Commissions and settings

class SettingsOut(BaseModel):
    default_commission_percent: Decimal


class SettingsIn(BaseModel):
    default_commission_percent: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)


class CommissionIn(BaseModel):
    # null removes the restaurant's override, so the platform default applies again.
    percent: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)


class CommissionRowOut(BaseModel):
    restaurant_id: uuid.UUID
    name: str
    status: str
    percent: Decimal | None
    effective_percent: Decimal


# Monitoring

class OrderMonitorOut(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    payment_method: str
    payment_status: str
    restaurant_id: uuid.UUID
    restaurant_name: str
    total: Decimal
    created_at: datetime


class PaymentMonitorOut(BaseModel):
    id: uuid.UUID
    order_number: str
    provider: str
    provider_order_id: str | None
    provider_payment_id: str | None
    amount: Decimal
    status: str
    failure_reason: str | None
    created_at: datetime


class RefundMonitorOut(BaseModel):
    id: uuid.UUID
    order_number: str
    provider_refund_id: str | None
    amount: Decimal
    status: str
    reason: str
    failure_reason: str | None
    created_at: datetime


class AuditOut(BaseModel):
    id: uuid.UUID
    actor_email: str | None
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, Any]
    created_at: datetime
