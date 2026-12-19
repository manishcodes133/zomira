"""Pure pricing rules. No database or request objects here, so every rule is unit-tested directly.

Every amount is rounded to paise (two decimals, half up). The backend is the only place totals are computed.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

HUNDRED = Decimal("100")
ZERO = Decimal("0.00")


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def unit_price(base_price: Decimal, variant_delta: Decimal | None, addon_prices: Iterable[Decimal]) -> Decimal:
    """One dish with its chosen size and add-ons, before quantity."""
    return money(base_price + (variant_delta or ZERO) + sum(addon_prices, ZERO))


def line_total(unit: Decimal, quantity: int) -> Decimal:
    return money(unit * quantity)


@dataclass(frozen=True)
class Discount:
    discount_type: Literal["percent", "flat"]
    value: Decimal
    max_discount: Decimal | None = None


@dataclass(frozen=True)
class Fees:
    delivery_fee: Decimal
    free_delivery_threshold: Decimal
    gst_percent: Decimal


@dataclass(frozen=True)
class Totals:
    subtotal: Decimal
    discount: Decimal
    taxable_amount: Decimal
    tax_percent: Decimal
    tax: Decimal
    delivery_fee: Decimal
    total: Decimal


def discount_amount(discount: Discount | None, subtotal: Decimal) -> Decimal:
    """A discount never exceeds the subtotal, and a percentage discount respects its cap."""
    if discount is None:
        return ZERO
    if discount.discount_type == "percent":
        amount = subtotal * discount.value / HUNDRED
        if discount.max_discount is not None:
            amount = min(amount, discount.max_discount)
    else:
        amount = discount.value
    return min(money(amount), subtotal)


def compute_totals(subtotal: Decimal, discount: Discount | None, fees: Fees) -> Totals:
    """Tax is charged on the food value after discount. The delivery fee is waived at or above the threshold."""
    discounted = discount_amount(discount, subtotal)
    taxable = subtotal - discounted
    tax = money(taxable * fees.gst_percent / HUNDRED)
    delivery = ZERO if subtotal >= fees.free_delivery_threshold else money(fees.delivery_fee)
    return Totals(
        subtotal=subtotal,
        discount=discounted,
        taxable_amount=taxable,
        tax_percent=fees.gst_percent,
        tax=tax,
        delivery_fee=delivery,
        total=taxable + tax + delivery,
    )
