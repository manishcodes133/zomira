"""Checks a cart against the live menu and restaurant state, and prices each line.

Pure: callers load the cart (with its menu and restaurant) and the stock levels first. The cart view and
checkout both use this, so they can never disagree about what blocks an order.
"""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from app.modules.cart.models import Cart, CartItem
from app.modules.discovery.schemas import is_open_now
from app.modules.inventory.models import InventoryLevel
from app.modules.inventory.rules import is_in_stock
from app.modules.pricing.engine import ZERO, line_total, unit_price
from app.modules.restaurants.constants import RestaurantStatus


@dataclass(frozen=True)
class Issue:
    code: str
    message: str


@dataclass(frozen=True)
class LineEvaluation:
    line: CartItem
    unit_price: Decimal
    line_total: Decimal
    issues: tuple[Issue, ...]


@dataclass(frozen=True)
class CartEvaluation:
    cart: Cart | None
    lines: tuple[LineEvaluation, ...] = ()
    subtotal: Decimal = ZERO
    restaurant_issues: tuple[Issue, ...] = field(default=())

    @property
    def item_count(self) -> int:
        return sum(entry.line.quantity for entry in self.lines)

    @property
    def blocking_issues(self) -> list[Issue]:
        line_issues = [issue for entry in self.lines for issue in entry.issues]
        return [*line_issues, *self.restaurant_issues]

    @property
    def can_checkout(self) -> bool:
        return bool(self.lines) and not self.blocking_issues


def evaluate_cart(cart: Cart | None, inventory: Mapping[uuid.UUID, InventoryLevel], now: datetime) -> CartEvaluation:
    if cart is None or not cart.items:
        return CartEvaluation(cart=cart)

    entries = tuple(_evaluate_line(line, inventory) for line in cart.items)
    subtotal = sum((entry.line_total for entry in entries), ZERO)
    restaurant_issues = _restaurant_issues(cart, subtotal, now)
    return CartEvaluation(
        cart=cart,
        lines=entries,
        subtotal=subtotal,
        restaurant_issues=restaurant_issues,
    )


def _evaluate_line(line: CartItem, inventory: Mapping[uuid.UUID, InventoryLevel]) -> LineEvaluation:
    item = line.menu_item
    price = unit_price(
        item.base_price,
        line.variant.price_delta if line.variant is not None else None,
        [addon.price for addon in line.addons],
    )
    return LineEvaluation(
        line=line,
        unit_price=price,
        line_total=line_total(price, line.quantity),
        issues=tuple(_line_issues(line, inventory)),
    )


def _line_issues(line: CartItem, inventory: Mapping[uuid.UUID, InventoryLevel]) -> list[Issue]:
    item = line.menu_item
    issues: list[Issue] = []

    level = inventory.get(item.id)
    if not item.is_available:
        issues.append(Issue("item_unavailable", f"{item.name} is switched off right now."))
    elif not is_in_stock(level.quantity if level else None):
        issues.append(Issue("sold_out", f"{item.name} is sold out."))

    # The menu changed after the dish was added: a size was added, or an add-on group rule changed.
    if item.variants and line.variant_id is None:
        issues.append(Issue("options_changed", f"Choose a size for {item.name} again."))
    if line.variant is not None and not line.variant.is_available:
        issues.append(Issue("variant_unavailable", f"The {line.variant.name} size of {item.name} is unavailable."))

    for group in item.addon_groups:
        chosen = [addon for addon in line.addons if addon.addon_group_id == group.id]
        if not group.min_select <= len(chosen) <= group.max_select:
            issues.append(Issue("options_changed", f"Review the {group.name} add-ons for {item.name}."))
    if any(not addon.is_available for addon in line.addons):
        issues.append(Issue("addon_unavailable", f"An add-on for {item.name} is unavailable."))
    return issues


def _restaurant_issues(cart: Cart, subtotal: Decimal, now: datetime) -> tuple[Issue, ...]:
    restaurant = cart.restaurant
    issues: list[Issue] = []
    if restaurant.status != RestaurantStatus.APPROVED.value:
        issues.append(Issue("restaurant_unavailable", f"{restaurant.name} is not taking orders right now."))
    elif not is_open_now(restaurant, now):
        issues.append(Issue("restaurant_closed", f"{restaurant.name} is closed right now."))
    if subtotal < restaurant.min_order_amount:
        shortfall = restaurant.min_order_amount - subtotal
        issues.append(
            Issue(
                "below_minimum",
                f"Add food worth ₹{shortfall:,.2f} more. The minimum order is ₹{restaurant.min_order_amount:,.2f}.",
            )
        )
    return tuple(issues)
