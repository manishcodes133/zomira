import uuid
from datetime import datetime, time
from decimal import Decimal

from pydantic import BaseModel

from app.modules.menus.schemas import MenuOut
from app.modules.restaurants.models import Restaurant
from app.shared.clock import is_within_hours


class ChipOut(BaseModel):
    """A cuisine or category shown as a label."""

    id: uuid.UUID
    name: str
    slug: str


class CategoryTileOut(ChipOut):
    restaurant_count: int


class HoursOut(BaseModel):
    day_of_week: int
    is_closed: bool
    opens_at: str | None  # HH:MM
    closes_at: str | None  # HH:MM


class RestaurantCardOut(BaseModel):
    """One restaurant in a list. Carries no menu, so lists stay small."""

    id: uuid.UUID
    slug: str
    name: str
    city: str
    price_category: int
    avg_prep_time_minutes: int
    min_order_amount: Decimal
    cuisines: list[ChipOut]
    is_accepting_orders: bool
    # True only when the restaurant accepts orders AND it is inside its opening hours right now.
    is_open_now: bool
    # null for visitors; true or false for signed-in customers.
    is_favourite: bool | None


class RestaurantDetailOut(RestaurantCardOut):
    description: str | None
    phone: str
    address_line1: str
    address_line2: str | None
    state: str
    postal_code: str
    categories: list[ChipOut]
    operating_hours: list[HoursOut]
    menu: MenuOut


class HomeOut(BaseModel):
    categories: list[CategoryTileOut]
    cuisines: list[CategoryTileOut]
    open_now: list[RestaurantCardOut]
    newly_added: list[RestaurantCardOut]


def hhmm(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value else None


def is_open_now(restaurant: Restaurant, at: datetime) -> bool:
    if not restaurant.is_accepting_orders:
        return False
    return any(
        is_within_hours(hour.day_of_week, hour.is_closed, hour.opens_at, hour.closes_at, at)
        for hour in restaurant.operating_hours
    )


def chips(items: list) -> list[ChipOut]:  # type: ignore[type-arg]
    return [ChipOut(id=item.id, name=item.name, slug=item.slug) for item in items]


def card_out(restaurant: Restaurant, at: datetime, favourite: bool | None) -> RestaurantCardOut:
    return RestaurantCardOut(
        id=restaurant.id,
        slug=restaurant.slug,
        name=restaurant.name,
        city=restaurant.city,
        price_category=restaurant.price_category,
        avg_prep_time_minutes=restaurant.avg_prep_time_minutes,
        min_order_amount=restaurant.min_order_amount,
        cuisines=chips(restaurant.cuisines),
        is_accepting_orders=restaurant.is_accepting_orders,
        is_open_now=is_open_now(restaurant, at),
        is_favourite=favourite,
    )
