import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.integrations.payments import registry
from app.modules.addresses.models import UserAddress
from app.modules.cart.evaluation import LineEvaluation
from app.modules.cart.models import Cart
from app.modules.cart.repository import CartRepository
from app.modules.checkout.pricing import PricedCheckout, price_checkout
from app.modules.cart.schemas import issue_out
from app.modules.coupons.models import Coupon
from app.modules.delivery.dispatch import open_for_order
from app.modules.notifications.service import record_order_change
from app.realtime.outbox import commit_and_publish
from app.modules.orders.constants import (
    Actor,
    OrderStatus,
    PaymentAttemptStatus,
    PaymentMethod,
    PaymentStatus,
)
from app.modules.orders.errors import (
    CashOnDeliveryUnavailableError,
    CheckoutBlockedError,
    OrderTransitionError,
)
from app.modules.orders.lifecycle import expire_unpaid, transition
from app.modules.orders.models import Order, OrderItem, Payment
from app.modules.orders.payments import PaymentService, checkout_payload
from app.modules.orders.repository import OrderRepository, history_row, reserve_coupon, reserve_stock
from app.modules.orders.schemas import (
    CancelIn,
    CheckoutOut,
    OrderOut,
    OrderSummaryOut,
    PlaceOrderIn,
    PlaceOrderOut,
    RestaurantStatusIn,
    RestaurantSummaryOut,
    VerifyPaymentIn,
)
from app.modules.orders.analytics import restaurant_summary
from app.modules.orders.views import order_out, summary_out
from app.modules.restaurants.access import resolve_access
from app.modules.restaurants.constants import Membership
from app.modules.users.models import User

MAX_PREP_DELAY_MINUTES = 120
# Customers and restaurants see at most this many orders in one list.
EXPIRY_SWEEP_LIMIT = 50
ORDER_NUMBER_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # no 0/O or 1/I/L, so numbers can be read aloud
RESTAURANT_TARGETS = {
    "confirmed": OrderStatus.CONFIRMED,
    "preparing": OrderStatus.PREPARING,
    "ready_for_pickup": OrderStatus.READY_FOR_PICKUP,
}


def new_order_number() -> str:
    return "ZM" + "".join(secrets.choice(ORDER_NUMBER_ALPHABET) for _ in range(8))


class OrderService:
    """Order placement, customer actions and restaurant actions. Each mutation runs in one transaction and takes the
    row lock on the order (or the cart) first, so two requests cannot both act on the same state."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._orders = OrderRepository(session)
        self._payments = PaymentService(session)

    # ----- Customer ----------------------------------------------------------------------------------------------

    async def place(self, user: User, body: PlaceOrderIn, now: datetime) -> PlaceOrderOut:
        # Lock the cart before anything else. A repeated request waits here, then finds the order the first one saved.
        cart_repo = CartRepository(self._session)
        await cart_repo.load_for_user(user.id, lock=True)

        existing = await self._orders.find_by_request(user.id, body.client_request_id)
        if existing is not None:
            return await self._response(existing, user, now)

        await self._expire_due(now)
        priced = await price_checkout(self._session, user, body.address_id, body.coupon_code, now)
        if not priced.evaluation.can_checkout:
            raise CheckoutBlockedError([issue_out(issue).model_dump() for issue in priced.evaluation.blocking_issues])

        settings = get_settings()
        online = body.payment_method == PaymentMethod.RAZORPAY.value
        if not online and (not settings.cod_enabled or priced.totals.total > settings.cod_max_amount):
            raise CashOnDeliveryUnavailableError(
                "Cash on delivery is not available for this order. Pay online instead."
                if settings.cod_enabled
                else "Cash on delivery is not available right now."
            )
        if online:
            registry.get_payment_provider()  # fails with 503 before anything is saved, if online payment is off

        order = self._new_order(user, priced, body, now, online=online)
        self._session.add(order)
        await self._session.flush()

        cart = priced.cart
        for entry in priced.evaluation.lines:
            self._session.add(_order_item(order, entry))
        await reserve_stock(self._session, _stock_needed(priced))
        if priced.coupon is not None:
            await reserve_coupon(self._session, priced.coupon.id)

        self._session.add(history_row(order, None, order.status, Actor.CUSTOMER.value, user.id, None, now))
        checkout: CheckoutOut | None = None
        if online:
            checkout = await self._payments.open_attempt(order, now)
        else:
            self._session.add(
                Payment(
                    order_id=order.id,
                    provider=PaymentMethod.COD.value,
                    amount=order.total,
                    currency=order.currency,
                    status=PaymentAttemptStatus.COD_PENDING.value,
                )
            )
        if not online:
            await record_order_change(
                self._session,
                order_id=order.id,
                order_number=order.order_number,
                customer_id=user.id,
                restaurant_id=order.restaurant_id,
                restaurant_name=order.restaurant_name,
                status=OrderStatus.PLACED.value,
                item_count=len(priced.evaluation.lines),
                now=now,
            )
        await self._session.execute(delete(Cart).where(Cart.id == cart.id))
        await commit_and_publish(self._session)

        saved = await self._orders.get_for_user(user.id, order.id)
        assert saved is not None  # just committed by this request
        return PlaceOrderOut(order=order_out(saved, now), checkout=checkout)

    async def list_for_user(self, user: User, limit: int, now: datetime) -> list[OrderSummaryOut]:
        await self._expire_due(now, user_id=user.id)
        await commit_and_publish(self._session)
        return [summary_out(order) for order in await self._orders.list_for_user(user.id, limit)]

    async def get_for_user(self, user: User, order_id: uuid.UUID, now: datetime) -> OrderOut:
        await self._expire_due(now, user_id=user.id)
        await commit_and_publish(self._session)
        order = await self._orders.get_for_user(user.id, order_id)
        if order is None:
            raise NotFoundError("Order not found.")
        return order_out(order, now)

    async def cancel(self, user: User, order_id: uuid.UUID, body: CancelIn, now: datetime) -> OrderOut:
        order = await self._orders.lock(order_id)
        if order is None or order.user_id != user.id:
            raise NotFoundError("Order not found.")
        current = OrderStatus(order.status)
        reason = body.reason or "Cancelled by customer."

        if current == OrderStatus.PENDING_PAYMENT:
            await transition(self._session, order, OrderStatus.CANCELLED, actor=Actor.CUSTOMER, now=now, actor_user_id=user.id, note=reason)
            _close_attempts(order, "Cancelled by customer.")
            order.payment_status = PaymentStatus.NOT_PAID.value
        elif current == OrderStatus.PLACED and order.payment_method == PaymentMethod.COD.value:
            await transition(self._session, order, OrderStatus.CANCELLED, actor=Actor.CUSTOMER, now=now, actor_user_id=user.id, note=reason)
            _close_attempts(order, "Cancelled by customer.")
            order.payment_status = PaymentStatus.NOT_PAID.value
        elif current == OrderStatus.PLACED:
            await transition(self._session, order, OrderStatus.REFUND_PENDING, actor=Actor.CUSTOMER, now=now, actor_user_id=user.id, note=reason)
            await self._payments.request_refund(order, now, reason=reason)
        else:
            raise OrderTransitionError("This order can no longer be cancelled.")

        order.cancellation_reason = reason
        await commit_and_publish(self._session)
        return await self._reload(user.id, order.id, now)

    async def retry_payment(self, user: User, order_id: uuid.UUID, now: datetime) -> CheckoutOut:
        return await self._payments.retry_attempt(user.id, order_id, now)

    async def verify_payment(self, user: User, order_id: uuid.UUID, body: VerifyPaymentIn, now: datetime) -> OrderOut:
        order = await self._payments.verify_checkout(user.id, order_id, body, now)
        return await self._reload(user.id, order.id, now)

    # ----- Restaurant --------------------------------------------------------------------------------------------

    async def list_for_restaurant(
        self, user: User, restaurant_id: uuid.UUID, statuses: list[str], limit: int, now: datetime
    ) -> list[OrderOut]:
        await resolve_access(self._session, restaurant_id, user)
        orders = await self._orders.list_for_restaurant(restaurant_id, statuses, limit)
        return [order_out(order, now) for order in orders]

    async def get_for_restaurant(self, user: User, restaurant_id: uuid.UUID, order_id: uuid.UUID, now: datetime) -> OrderOut:
        await resolve_access(self._session, restaurant_id, user)
        order = await self._orders.get_for_restaurant(restaurant_id, order_id)
        if order is None:
            raise NotFoundError("Order not found.")
        return order_out(order, now)

    async def restaurant_update(
        self, user: User, restaurant_id: uuid.UUID, order_id: uuid.UUID, body: RestaurantStatusIn, now: datetime
    ) -> OrderOut:
        access = await resolve_access(self._session, restaurant_id, user)
        if access.membership == Membership.ADMIN:
            raise ForbiddenError("Platform administrators cannot change order status.")

        order = await self._orders.lock(order_id)
        if order is None or order.restaurant_id != restaurant_id:
            raise NotFoundError("Order not found.")

        if body.to_status == "rejected":
            await self._reject(order, user, body.reason or "Rejected by the restaurant.", now)
        else:
            await transition(
                self._session,
                order,
                RESTAURANT_TARGETS[body.to_status],
                actor=Actor.RESTAURANT,
                now=now,
                actor_user_id=user.id,
                note=body.reason,
            )
            if body.to_status == "ready_for_pickup":
                # The order is now waiting for a rider. Dispatch offers it, in the same transaction.
                await open_for_order(self._session, order, now)
        await commit_and_publish(self._session)
        saved = await self._orders.get_for_restaurant(restaurant_id, order.id)
        assert saved is not None
        return order_out(saved, now)

    async def add_preparation_delay(
        self, user: User, restaurant_id: uuid.UUID, order_id: uuid.UUID, minutes: int, now: datetime
    ) -> OrderOut:
        access = await resolve_access(self._session, restaurant_id, user)
        if access.membership == Membership.ADMIN:
            raise ForbiddenError("Platform administrators cannot change order status.")
        order = await self._orders.lock(order_id)
        if order is None or order.restaurant_id != restaurant_id:
            raise NotFoundError("Order not found.")
        if order.status not in (OrderStatus.CONFIRMED.value, OrderStatus.PREPARING.value):
            raise OrderTransitionError("A delay can be added only after the restaurant accepts the order.")
        total = order.prep_delay_minutes + minutes
        if total > MAX_PREP_DELAY_MINUTES:
            raise ConflictError(
                f"The preparation delay cannot exceed {MAX_PREP_DELAY_MINUTES} minutes in total.",
                code="delay_limit",
            )
        order.prep_delay_minutes = total
        self._session.add(
            history_row(
                order,
                order.status,
                order.status,
                Actor.RESTAURANT.value,
                user.id,
                f"Preparation delayed by {minutes} minutes.",
                now,
            )
        )
        await commit_and_publish(self._session)
        return await self._reload_restaurant(restaurant_id, order.id, now)

    async def dashboard_summary(self, user: User, restaurant_id: uuid.UUID, days: int, now: datetime) -> RestaurantSummaryOut:
        await resolve_access(self._session, restaurant_id, user)
        return await restaurant_summary(self._session, restaurant_id, days, now)

    async def _reload_restaurant(self, restaurant_id: uuid.UUID, order_id: uuid.UUID, now: datetime) -> OrderOut:
        saved = await self._orders.get_for_restaurant(restaurant_id, order_id)
        assert saved is not None
        return order_out(saved, now)

    async def _reject(self, order: Order, user: User, reason: str, now: datetime) -> None:
        order.cancellation_reason = reason
        if order.payment_status == PaymentStatus.PAID.value:
            await transition(self._session, order, OrderStatus.REFUND_PENDING, actor=Actor.RESTAURANT, now=now, actor_user_id=user.id, note=reason)
            await self._payments.request_refund(order, now, reason=reason)
        else:
            await transition(self._session, order, OrderStatus.REJECTED, actor=Actor.RESTAURANT, now=now, actor_user_id=user.id, note=reason)
            order.payment_status = PaymentStatus.NOT_PAID.value
            _close_attempts(order, "Rejected by the restaurant.")

    # ----- Shared ------------------------------------------------------------------------------------------------

    async def _expire_due(self, now: datetime, user_id: uuid.UUID | None = None) -> None:
        """Closes unpaid online orders whose payment window has passed. Runs on order actions, and becomes a background
        job in Phase 10."""
        for order_id in await self._orders.due_pending_ids(now, EXPIRY_SWEEP_LIMIT, user_id):
            order = await self._orders.lock(order_id)
            if order is not None and order.status == OrderStatus.PENDING_PAYMENT.value and order.pending_expires_at and order.pending_expires_at <= now:
                await expire_unpaid(self._session, order, now=now)

    async def _reload(self, user_id: uuid.UUID, order_id: uuid.UUID, now: datetime) -> OrderOut:
        saved = await self._orders.get_for_user(user_id, order_id)
        assert saved is not None
        return order_out(saved, now)

    async def _response(self, order: Order, user: User, now: datetime) -> PlaceOrderOut:
        saved = await self._orders.get_for_user(user.id, order.id)
        assert saved is not None
        open_attempt = next((p for p in saved.payments if p.status == PaymentAttemptStatus.CREATED.value), None)
        checkout = checkout_payload(saved, open_attempt) if open_attempt and saved.status == OrderStatus.PENDING_PAYMENT.value else None
        return PlaceOrderOut(order=order_out(saved, now), checkout=checkout)

    def _new_order(self, user: User, priced: PricedCheckout, body: PlaceOrderIn, now: datetime, *, online: bool) -> Order:
        settings = get_settings()
        address: UserAddress = priced.address
        coupon: Coupon | None = priced.coupon
        totals = priced.totals
        restaurant = priced.cart.restaurant
        return Order(
            order_number=new_order_number(),
            client_request_id=body.client_request_id,
            user_id=user.id,
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
            status=(OrderStatus.PENDING_PAYMENT if online else OrderStatus.PLACED).value,
            payment_method=body.payment_method,
            payment_status=(PaymentStatus.PENDING if online else PaymentStatus.COD_DUE).value,
            pending_expires_at=now + timedelta(minutes=settings.payment_timeout_minutes) if online else None,
            placed_at=None if online else now,
            stock_released=False,
            recipient_name=address.recipient_name,
            phone=address.phone,
            line1=address.line1,
            line2=address.line2,
            landmark=address.landmark,
            city=address.city,
            state=address.state,
            postal_code=address.postal_code,
            coupon_id=coupon.id if coupon else None,
            coupon_code=coupon.code if coupon else None,
            subtotal=totals.subtotal,
            discount=totals.discount,
            taxable_amount=totals.taxable_amount,
            tax_percent=totals.tax_percent,
            tax=totals.tax,
            delivery_fee=totals.delivery_fee,
            total=totals.total,
            currency="INR",
        )


def _order_item(order: Order, entry: LineEvaluation) -> OrderItem:
    line = entry.line
    item = line.menu_item
    return OrderItem(
        order_id=order.id,
        menu_item_id=item.id,
        name=item.name,
        food_type=item.food_type,
        variant_name=line.variant.name if line.variant is not None else None,
        variant_price_delta=line.variant.price_delta if line.variant is not None else None,
        addons=[{"name": addon.name, "price": str(addon.price)} for addon in line.addons],
        unit_price=entry.unit_price,
        quantity=line.quantity,
        line_total=entry.line_total,
    )


def _stock_needed(priced: PricedCheckout) -> dict[uuid.UUID, tuple[str, int]]:
    needed: dict[uuid.UUID, tuple[str, int]] = {}
    for entry in priced.evaluation.lines:
        item = entry.line.menu_item
        name, quantity = needed.get(item.id, (item.name, 0))
        needed[item.id] = (name, quantity + entry.line.quantity)
    return needed


def _close_attempts(order: Order, reason: str) -> None:
    for attempt in order.payments:
        if attempt.status in (PaymentAttemptStatus.CREATED.value, PaymentAttemptStatus.COD_PENDING.value):
            attempt.status = PaymentAttemptStatus.FAILED.value
            attempt.failure_reason = reason
