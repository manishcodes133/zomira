import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.modules.addresses.models import UserAddress
from app.modules.addresses.schemas import AddressOut
from app.modules.cart.errors import CartEmptyError
from app.modules.cart.evaluation import evaluate_cart
from app.modules.cart.repository import CartRepository
from app.modules.cart.schemas import cart_out, issue_out
from app.modules.checkout.schemas import CouponOut, QuoteIn, QuoteOut, TotalsOut
from app.modules.coupons.models import Coupon
from app.modules.coupons.rules import check_coupon
from app.modules.menus.repository import MenuRepository
from app.modules.pricing.engine import Fees, compute_totals
from app.modules.users.models import User


class CheckoutService:
    """Prices a cart for one delivery address. Every amount is recalculated here; nothing from the client is trusted."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def quote(self, user: User, body: QuoteIn, now: datetime) -> QuoteOut:
        address = await self._address(user, body.address_id)

        cart = await CartRepository(self._session).load_for_user(user.id)
        if cart is None or not cart.items:
            raise CartEmptyError()
        inventory = await MenuRepository(self._session).inventory_for_restaurant(cart.restaurant_id)
        evaluation = evaluate_cart(cart, inventory, now)

        coupon: Coupon | None = None
        discount = None
        if body.coupon_code:
            coupon = await self._coupon(body.coupon_code)
            discount = check_coupon(
                coupon,
                restaurant_id=cart.restaurant_id,
                subtotal=evaluation.subtotal,
                now=now,
            )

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

        view = cart_out(evaluation, now)
        return QuoteOut(
            restaurant=view.restaurant,  # type: ignore[arg-type]  # non-empty cart always has a restaurant
            lines=view.lines,
            address=AddressOut.model_validate(address),
            coupon=CouponOut(
                code=coupon.code,
                description=coupon.description,
                discount_type=coupon.discount_type,
                value=coupon.value,
            )
            if coupon is not None
            else None,
            totals=TotalsOut(
                subtotal=totals.subtotal,
                discount=totals.discount,
                taxable_amount=totals.taxable_amount,
                tax_percent=totals.tax_percent,
                tax=totals.tax,
                delivery_fee=totals.delivery_fee,
                total=totals.total,
            ),
            issues=[issue_out(issue) for issue in evaluation.blocking_issues],
            can_place_order=evaluation.can_checkout,
        )

    async def _address(self, user: User, address_id: uuid.UUID) -> UserAddress:
        result = await self._session.execute(
            select(UserAddress).where(UserAddress.id == address_id, UserAddress.user_id == user.id)
        )
        address = result.scalar_one_or_none()
        if address is None:
            raise NotFoundError("Address not found.")
        return address

    async def _coupon(self, code: str) -> Coupon | None:
        result = await self._session.execute(select(Coupon).where(Coupon.code == code.strip().upper()))
        return result.scalar_one_or_none()
