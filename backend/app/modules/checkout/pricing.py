"""Prices the signed-in customer's cart for one delivery address.

Quotes and order placement both call price_checkout(), so the total a customer sees is the total they pay.
Nothing from the client is trusted: the cart, menu, coupon and address are all read from the database here.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.modules.addresses.models import UserAddress
from app.modules.cart.errors import CartEmptyError
from app.modules.cart.evaluation import CartEvaluation, evaluate_cart
from app.modules.cart.models import Cart
from app.modules.cart.repository import CartRepository
from app.modules.coupons.models import Coupon
from app.modules.coupons.rules import check_coupon
from app.modules.menus.repository import MenuRepository
from app.modules.pricing.engine import Discount, Fees, Totals, compute_totals
from app.modules.users.models import User


@dataclass(frozen=True)
class PricedCheckout:
    cart: Cart
    evaluation: CartEvaluation
    address: UserAddress
    coupon: Coupon | None
    discount: Discount | None
    totals: Totals


async def price_checkout(
    session: AsyncSession,
    user: User,
    address_id: uuid.UUID,
    coupon_code: str | None,
    now: datetime,
    *,
    lock_cart: bool = False,
) -> PricedCheckout:
    """Raises CartEmptyError, NotFoundError (address or coupon) or CouponInvalidError. Blocking issues are not raised
    here: the caller decides whether they stop the operation (quotes show them, placement refuses)."""
    address = await _address(session, user, address_id)

    cart = await CartRepository(session).load_for_user(user.id, lock=lock_cart)
    if cart is None or not cart.items:
        raise CartEmptyError()
    inventory = await MenuRepository(session).inventory_for_restaurant(cart.restaurant_id)
    evaluation = evaluate_cart(cart, inventory, now)

    coupon: Coupon | None = None
    discount: Discount | None = None
    if coupon_code:
        coupon = await _coupon(session, coupon_code)
        discount = check_coupon(coupon, restaurant_id=cart.restaurant_id, subtotal=evaluation.subtotal, now=now)

    settings = get_settings()
    totals = compute_totals(
        evaluation.subtotal,
        discount,
        Fees(
            delivery_fee=settings.delivery_fee,
            free_delivery_threshold=settings.free_delivery_threshold,
            gst_percent=settings.food_gst_percent,
        ),
    )
    return PricedCheckout(
        cart=cart,
        evaluation=evaluation,
        address=address,
        coupon=coupon,
        discount=discount,
        totals=totals,
    )


async def _address(session: AsyncSession, user: User, address_id: uuid.UUID) -> UserAddress:
    result = await session.execute(
        select(UserAddress).where(UserAddress.id == address_id, UserAddress.user_id == user.id)
    )
    address = result.scalar_one_or_none()
    if address is None:
        raise NotFoundError("Address not found.")
    return address


async def _coupon(session: AsyncSession, code: str) -> Coupon | None:
    result = await session.execute(select(Coupon).where(Coupon.code == code.strip().upper()))
    return result.scalar_one_or_none()
