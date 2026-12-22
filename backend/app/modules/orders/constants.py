from enum import StrEnum


class OrderStatus(StrEnum):
    PENDING_PAYMENT = "pending_payment"
    PLACED = "placed"
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    READY_FOR_PICKUP = "ready_for_pickup"
    PICKED_UP = "picked_up"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    PAYMENT_FAILED = "payment_failed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    REFUND_PENDING = "refund_pending"
    REFUNDED = "refunded"


class Actor(StrEnum):
    """Who may request a transition. The service layer checks the actor before it calls the state machine."""

    CUSTOMER = "customer"
    RESTAURANT = "restaurant"
    PAYMENT = "payment"  # webhooks and payment verification
    SYSTEM = "system"  # timeouts
    DELIVERY = "delivery"  # Phase 09


class PaymentMethod(StrEnum):
    RAZORPAY = "razorpay"
    COD = "cod"


class PaymentStatus(StrEnum):
    """Where the money stands for the order as a whole. Individual attempts live in the payments table."""

    PENDING = "pending"  # online payment not yet received
    PAID = "paid"
    COD_DUE = "cod_due"  # cash to be collected on delivery
    NOT_PAID = "not_paid"  # closed before any money moved
    REFUND_PENDING = "refund_pending"
    REFUNDED = "refunded"


class PaymentAttemptStatus(StrEnum):
    CREATED = "created"  # provider order exists, customer has not paid yet
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
    COD_PENDING = "cod_pending"  # cash on delivery: nothing to pay online


class RefundStatus(StrEnum):
    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


ORDER_STATUS_VALUES = tuple(status.value for status in OrderStatus)

# A customer's order can be retried online only while it is still awaiting payment.
ACTIVE_STATUSES = frozenset(
    {
        OrderStatus.PENDING_PAYMENT,
        OrderStatus.PLACED,
        OrderStatus.CONFIRMED,
        OrderStatus.PREPARING,
        OrderStatus.READY_FOR_PICKUP,
        OrderStatus.PICKED_UP,
        OrderStatus.OUT_FOR_DELIVERY,
    }
)

# Ending in one of these returns the reserved food to the menu and gives back any coupon redemption.
RELEASES_STOCK_ON = frozenset(
    {
        OrderStatus.PAYMENT_FAILED,
        OrderStatus.CANCELLED,
        OrderStatus.REJECTED,
        OrderStatus.REFUND_PENDING,
    }
)
