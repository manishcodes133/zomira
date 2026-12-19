import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.cart.evaluation import CartEvaluation, Issue
from app.modules.cart.models import MAX_LINE_QUANTITY
from app.modules.discovery.schemas import is_open_now
from app.modules.restaurants.models import Restaurant


class CartItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    menu_item_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    addon_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    quantity: int = Field(default=1, ge=1, le=MAX_LINE_QUANTITY)


class CartItemPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(ge=1, le=MAX_LINE_QUANTITY)


class IssueOut(BaseModel):
    code: str
    message: str


class CartVariantOut(BaseModel):
    id: uuid.UUID
    name: str
    price_delta: Decimal


class CartAddonOut(BaseModel):
    id: uuid.UUID
    name: str
    price: Decimal


class CartLineOut(BaseModel):
    id: uuid.UUID
    menu_item_id: uuid.UUID
    name: str
    food_type: str
    variant: CartVariantOut | None
    addons: list[CartAddonOut]
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    issues: list[IssueOut]


class CartRestaurantOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    is_accepting_orders: bool
    is_open_now: bool
    min_order_amount: Decimal


class CartOut(BaseModel):
    restaurant: CartRestaurantOut | None
    lines: list[CartLineOut]
    item_count: int
    subtotal: Decimal
    # Restaurant-level problems, such as being closed or below the minimum order.
    issues: list[IssueOut]
    # True only when there are lines and nothing blocks an order. The checkout page re-checks everything.
    can_checkout: bool


def issue_out(issue: Issue) -> IssueOut:
    return IssueOut(code=issue.code, message=issue.message)


def restaurant_out(restaurant: Restaurant, now: datetime) -> CartRestaurantOut:
    return CartRestaurantOut(
        id=restaurant.id,
        slug=restaurant.slug,
        name=restaurant.name,
        is_accepting_orders=restaurant.is_accepting_orders,
        is_open_now=is_open_now(restaurant, now),
        min_order_amount=restaurant.min_order_amount,
    )


def cart_out(evaluation: CartEvaluation, now: datetime) -> CartOut:
    cart = evaluation.cart
    if cart is None or not evaluation.lines:
        return CartOut(
            restaurant=None,
            lines=[],
            item_count=0,
            subtotal=Decimal("0.00"),
            issues=[],
            can_checkout=False,
        )

    lines = []
    for entry in evaluation.lines:
        line = entry.line
        item = line.menu_item
        lines.append(
            CartLineOut(
                id=line.id,
                menu_item_id=item.id,
                name=item.name,
                food_type=item.food_type,
                variant=CartVariantOut(id=line.variant.id, name=line.variant.name, price_delta=line.variant.price_delta)
                if line.variant is not None
                else None,
                addons=[CartAddonOut(id=addon.id, name=addon.name, price=addon.price) for addon in line.addons],
                quantity=line.quantity,
                unit_price=entry.unit_price,
                line_total=entry.line_total,
                issues=[issue_out(issue) for issue in entry.issues],
            )
        )
    return CartOut(
        restaurant=restaurant_out(cart.restaurant, now),
        lines=lines,
        item_count=evaluation.item_count,
        subtotal=evaluation.subtotal,
        issues=[issue_out(issue) for issue in evaluation.restaurant_issues],
        can_checkout=evaluation.can_checkout,
    )
