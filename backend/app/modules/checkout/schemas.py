import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.addresses.schemas import AddressOut
from app.modules.cart.schemas import CartLineOut, CartRestaurantOut, IssueOut


class QuoteIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    address_id: uuid.UUID
    coupon_code: str | None = Field(default=None, min_length=1, max_length=32)


class CouponOut(BaseModel):
    code: str
    description: str | None
    discount_type: str
    value: Decimal


class TotalsOut(BaseModel):
    subtotal: Decimal
    discount: Decimal
    taxable_amount: Decimal
    tax_percent: Decimal
    tax: Decimal
    delivery_fee: Decimal
    total: Decimal
    currency: str = "INR"


class QuoteOut(BaseModel):
    """What the order would cost right now. Nothing is saved; order creation is Phase 07."""

    restaurant: CartRestaurantOut
    lines: list[CartLineOut]
    address: AddressOut
    coupon: CouponOut | None
    totals: TotalsOut
    # Everything that blocks an order. Empty when can_place_order is true.
    issues: list[IssueOut]
    can_place_order: bool
