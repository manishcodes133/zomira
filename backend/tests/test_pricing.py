import uuid
from datetime import datetime
from decimal import Decimal

import pytest

from app.modules.coupons.errors import CouponInvalidError
from app.modules.coupons.models import Coupon
from app.modules.coupons.rules import check_coupon
from app.modules.pricing.engine import Discount, Fees, compute_totals, discount_amount, line_total, money, unit_price
from app.shared.clock import RESTAURANT_TIMEZONE

FEES = Fees(delivery_fee=Decimal("40.00"), free_delivery_threshold=Decimal("500.00"), gst_percent=Decimal("5.00"))
NOW = datetime(2026, 12, 21, 13, 0, tzinfo=RESTAURANT_TIMEZONE)


def test_money_rounds_half_up_to_paise() -> None:
    assert money(Decimal("0.125")) == Decimal("0.13")
    assert money(Decimal("10")) == Decimal("10.00")


def test_unit_price_adds_size_and_addons() -> None:
    assert unit_price(Decimal("320"), Decimal("80"), [Decimal("30"), Decimal("15")]) == Decimal("445.00")
    assert unit_price(Decimal("320"), None, []) == Decimal("320.00")


def test_line_total_multiplies_and_keeps_two_decimals() -> None:
    assert line_total(Decimal("249.99"), 3) == Decimal("749.97")


def test_percent_discount_respects_its_cap() -> None:
    capped = Discount("percent", Decimal("20"), max_discount=Decimal("40"))
    assert discount_amount(capped, Decimal("320")) == Decimal("40.00")
    assert discount_amount(Discount("percent", Decimal("10")), Decimal("320")) == Decimal("32.00")


def test_flat_discount_never_exceeds_subtotal() -> None:
    assert discount_amount(Discount("flat", Decimal("500")), Decimal("320")) == Decimal("320.00")
    assert discount_amount(None, Decimal("320")) == Decimal("0.00")


def test_tax_is_charged_after_discount() -> None:
    totals = compute_totals(Decimal("320"), Discount("flat", Decimal("50")), FEES)
    assert totals.discount == Decimal("50.00")
    assert totals.taxable_amount == Decimal("270.00")
    assert totals.tax == Decimal("13.50")
    assert totals.delivery_fee == Decimal("40.00")
    assert totals.total == Decimal("323.50")


def test_delivery_fee_waived_exactly_at_threshold() -> None:
    below = compute_totals(Decimal("499.99"), None, FEES)
    at = compute_totals(Decimal("500.00"), None, FEES)
    assert below.delivery_fee == Decimal("40.00")
    assert at.delivery_fee == Decimal("0.00")
    assert at.total == Decimal("525.00")


def coupon(**overrides: object) -> Coupon:
    values: dict[str, object] = {
        "code": "SAVE50",
        "discount_type": "flat",
        "value": Decimal("50"),
        "max_discount": None,
        "min_order_amount": Decimal("0"),
        "restaurant_id": None,
        "starts_at": None,
        "ends_at": None,
        "is_active": True,
    }
    values.update(overrides)
    return Coupon(**values)


RESTAURANT = uuid.uuid4()


def reason_of(error: CouponInvalidError) -> str:
    assert error.details is not None
    return error.details["reason"]


def test_unknown_or_inactive_coupon_is_not_found() -> None:
    with pytest.raises(CouponInvalidError) as missing:
        check_coupon(None, restaurant_id=RESTAURANT, subtotal=Decimal("320"), now=NOW)
    assert reason_of(missing.value) == "not_found"
    with pytest.raises(CouponInvalidError) as inactive:
        check_coupon(coupon(is_active=False), restaurant_id=RESTAURANT, subtotal=Decimal("320"), now=NOW)
    assert reason_of(inactive.value) == "not_found"


def test_coupon_window_is_checked() -> None:
    earlier = datetime(2026, 12, 1, tzinfo=RESTAURANT_TIMEZONE)
    later = datetime(2026, 12, 31, tzinfo=RESTAURANT_TIMEZONE)
    with pytest.raises(CouponInvalidError) as not_yet:
        check_coupon(coupon(starts_at=later), restaurant_id=RESTAURANT, subtotal=Decimal("320"), now=NOW)
    assert reason_of(not_yet.value) == "not_started"
    with pytest.raises(CouponInvalidError) as expired:
        check_coupon(coupon(ends_at=earlier), restaurant_id=RESTAURANT, subtotal=Decimal("320"), now=NOW)
    assert reason_of(expired.value) == "expired"


def test_coupon_is_limited_to_its_restaurant() -> None:
    with pytest.raises(CouponInvalidError) as wrong:
        check_coupon(coupon(restaurant_id=uuid.uuid4()), restaurant_id=RESTAURANT, subtotal=Decimal("320"), now=NOW)
    assert reason_of(wrong.value) == "wrong_restaurant"


def test_coupon_minimum_order_is_checked() -> None:
    with pytest.raises(CouponInvalidError) as small:
        check_coupon(coupon(min_order_amount=Decimal("400")), restaurant_id=RESTAURANT, subtotal=Decimal("320"), now=NOW)
    assert reason_of(small.value) == "below_minimum"
    assert "₹80.00" in small.value.message


def test_valid_coupon_returns_discount_terms() -> None:
    discount = check_coupon(
        coupon(discount_type="percent", value=Decimal("20"), max_discount=Decimal("40")),
        restaurant_id=RESTAURANT,
        subtotal=Decimal("320"),
        now=NOW,
    )
    assert discount == Discount("percent", Decimal("20"), Decimal("40"))
