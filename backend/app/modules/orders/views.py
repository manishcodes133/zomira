"""Turns order rows into API responses. Amounts are copied from the order, never recalculated."""

from datetime import datetime

from app.modules.orders.constants import OrderStatus, PaymentMethod
from app.modules.orders.models import Order
from app.modules.orders.schemas import (
    AddonOut,
    OrderAddressOut,
    OrderItemOut,
    OrderOut,
    OrderSummaryOut,
    OrderTotalsOut,
    PaymentAttemptOut,
    RefundOut,
    StatusEventOut,
)

CANCELLABLE = frozenset({OrderStatus.PENDING_PAYMENT.value, OrderStatus.PLACED.value})


def summary_out(order: Order) -> OrderSummaryOut:
    return OrderSummaryOut(
        id=order.id,
        order_number=order.order_number,
        status=order.status,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        item_count=sum(item.quantity for item in order.items),
        total=order.total,
        currency=order.currency,
        created_at=order.created_at,
    )


def order_out(order: Order, now: datetime) -> OrderOut:
    can_retry = (
        order.status == OrderStatus.PENDING_PAYMENT.value
        and order.payment_method == PaymentMethod.RAZORPAY.value
        and order.pending_expires_at is not None
        and order.pending_expires_at > now
    )
    return OrderOut(
        **summary_out(order).model_dump(),
        items=[
            OrderItemOut(
                id=item.id,
                name=item.name,
                food_type=item.food_type,
                variant_name=item.variant_name,
                addons=[AddonOut(name=addon["name"], price=addon["price"]) for addon in item.addons],
                unit_price=item.unit_price,
                quantity=item.quantity,
                line_total=item.line_total,
            )
            for item in order.items
        ],
        address=OrderAddressOut(
            recipient_name=order.recipient_name,
            phone=order.phone,
            line1=order.line1,
            line2=order.line2,
            landmark=order.landmark,
            city=order.city,
            state=order.state,
            postal_code=order.postal_code,
        ),
        totals=OrderTotalsOut(
            subtotal=order.subtotal,
            discount=order.discount,
            taxable_amount=order.taxable_amount,
            tax_percent=order.tax_percent,
            tax=order.tax,
            delivery_fee=order.delivery_fee,
            total=order.total,
            currency=order.currency,
        ),
        coupon_code=order.coupon_code,
        cancellation_reason=order.cancellation_reason,
        prep_delay_minutes=order.prep_delay_minutes,
        placed_at=order.placed_at,
        pending_expires_at=order.pending_expires_at,
        can_cancel=order.status in CANCELLABLE,
        can_retry_payment=can_retry,
        history=[
            StatusEventOut(from_status=event.from_status, to_status=event.to_status, note=event.note, created_at=event.created_at)
            for event in sorted(order.history, key=lambda event: event.created_at)
        ],
        payments=[
            PaymentAttemptOut(
                provider=attempt.provider,
                status=attempt.status,
                failure_reason=attempt.failure_reason,
                created_at=attempt.created_at,
            )
            for attempt in order.payments
        ],
        refunds=[
            RefundOut(amount=refund.amount, status=refund.status, reason=refund.reason, created_at=refund.created_at)
            for refund in order.refunds
        ],
    )
