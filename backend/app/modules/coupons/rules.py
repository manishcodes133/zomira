import uuid
from datetime import datetime
from decimal import Decimal

from app.modules.coupons.errors import CouponInvalidError
from app.modules.coupons.models import Coupon
from app.modules.pricing.engine import Discount

NOT_FOUND_MESSAGE = "This coupon code is not valid."


def check_coupon(
    coupon: Coupon | None,
    *,
    restaurant_id: uuid.UUID,
    subtotal: Decimal,
    now: datetime,
) -> Discount:
    """Returns the discount terms when the coupon can be used for this cart, or raises with the reason."""
    if coupon is None or not coupon.is_active:
        raise CouponInvalidError("not_found", NOT_FOUND_MESSAGE)
    if coupon.starts_at is not None and now < coupon.starts_at:
        raise CouponInvalidError("not_started", "This coupon is not active yet.")
    if coupon.ends_at is not None and now >= coupon.ends_at:
        raise CouponInvalidError("expired", "This coupon has expired.")
    if coupon.restaurant_id is not None and coupon.restaurant_id != restaurant_id:
        raise CouponInvalidError("wrong_restaurant", "This coupon is not valid for this restaurant.")
    if coupon.usage_limit is not None and coupon.redemption_count >= coupon.usage_limit:
        raise CouponInvalidError("exhausted", "This coupon has been fully used.")
    if subtotal < coupon.min_order_amount:
        raise CouponInvalidError(
            "below_minimum",
            f"Add food worth ₹{coupon.min_order_amount - subtotal:,.2f} more to use this coupon.",
        )
    return Discount(
        discount_type="percent" if coupon.discount_type == "percent" else "flat",
        value=coupon.value,
        max_discount=coupon.max_discount,
    )
