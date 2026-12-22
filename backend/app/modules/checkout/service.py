from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.checkout.pricing import PricedCheckout, price_checkout
from app.modules.checkout.schemas import CouponOut, QuoteIn, QuoteOut, TotalsOut
from app.modules.cart.schemas import cart_out, issue_out
from app.modules.addresses.schemas import AddressOut
from app.modules.users.models import User


class CheckoutService:
    """Prices a cart for one delivery address. Every amount is recalculated here; nothing from the client is trusted."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def quote(self, user: User, body: QuoteIn, now: datetime) -> QuoteOut:
        priced = await price_checkout(self._session, user, body.address_id, body.coupon_code, now)
        return quote_out(priced, now)


def quote_out(priced: PricedCheckout, now: datetime) -> QuoteOut:
    view = cart_out(priced.evaluation, now)
    coupon = priced.coupon
    totals = priced.totals
    return QuoteOut(
        restaurant=view.restaurant,  # type: ignore[arg-type]  # non-empty cart always has a restaurant
        lines=view.lines,
        address=AddressOut.model_validate(priced.address),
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
        issues=[issue_out(issue) for issue in priced.evaluation.blocking_issues],
        can_place_order=priced.evaluation.can_checkout,
    )
