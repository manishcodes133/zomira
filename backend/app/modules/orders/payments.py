"""Online payment for orders: opening payment attempts, verifying checkout results, gateway webhooks and refunds.

The rule that matters most: an order becomes paid only here, after the backend has confirmed the payment with the
gateway. A success message from the browser alone never changes an order.
"""

import hashlib
import json
import logging
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.realtime.outbox import commit_and_publish
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ServiceUnavailableError
from app.integrations.payments import registry
from app.integrations.payments.base import PaymentProvider, ProviderPayment
from app.integrations.payments.razorpay import verify_checkout_signature, verify_webhook_signature
from app.modules.orders.constants import (
    Actor,
    OrderStatus,
    PaymentAttemptStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
)
from app.modules.orders.errors import (
    OrderTransitionError,
    PaymentMismatchError,
    PaymentNotCapturedError,
    PaymentSignatureError,
    PaymentWindowClosedError,
    WebhookRetryError,
    WebhookSignatureError,
)
from app.modules.orders.lifecycle import expire_unpaid, transition
from app.modules.orders.models import Order, Payment, PaymentWebhookEvent, Refund
from app.modules.orders.repository import OrderRepository
from app.modules.orders.schemas import CheckoutOut, VerifyPaymentIn

logger = logging.getLogger(__name__)

PROVIDER_NAME = PaymentMethod.RAZORPAY.value
CHECKOUT_NAME = "ZOMIRA"


def to_paise(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


def checkout_payload(order: Order, attempt: Payment) -> CheckoutOut:
    settings = get_settings()
    assert attempt.provider_order_id is not None  # only online attempts reach here
    return CheckoutOut(
        order_id=order.id,
        order_number=order.order_number,
        key_id=settings.razorpay_key_id or "",
        provider_order_id=attempt.provider_order_id,
        amount_paise=to_paise(order.total),
        currency=order.currency,
        description=f"Order {order.order_number} from {order.restaurant_name}",
    )


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._orders = OrderRepository(session)

    # ----- Opening payments -------------------------------------------------------------------------------------

    async def open_attempt(self, order: Order, now: datetime) -> CheckoutOut:
        """Creates the gateway order for one payment attempt. Runs inside the caller's transaction, so a failure here
        rolls back the whole placement and nothing is left half-created."""
        provider = registry.get_payment_provider()
        provider_order = await provider.create_order(
            amount_paise=to_paise(order.total),
            currency=order.currency,
            receipt=order.order_number,
        )
        attempt = Payment(
            order_id=order.id,
            provider=PROVIDER_NAME,
            provider_order_id=provider_order.id,
            amount=order.total,
            currency=order.currency,
            status=PaymentAttemptStatus.CREATED.value,
        )
        self._session.add(attempt)
        await self._session.flush()
        return checkout_payload(order, attempt)

    async def retry_attempt(self, user_id: uuid.UUID, order_id: uuid.UUID, now: datetime) -> CheckoutOut:
        order = await self._orders.lock(order_id)
        if order is None or order.user_id != user_id:
            raise NotFoundError("Order not found.")
        if order.status != OrderStatus.PENDING_PAYMENT.value or order.payment_method != PaymentMethod.RAZORPAY.value:
            raise OrderTransitionError("This order is not waiting for payment.")
        if order.pending_expires_at is not None and order.pending_expires_at <= now:
            await expire_unpaid(self._session, order, now=now)
            await commit_and_publish(self._session)
            raise PaymentWindowClosedError()
        payload = await self.open_attempt(order, now)
        await commit_and_publish(self._session)
        return payload

    # ----- Verifying the checkout result -------------------------------------------------------------------------

    async def verify_checkout(self, user_id: uuid.UUID, order_id: uuid.UUID, body: VerifyPaymentIn, now: datetime) -> Order:
        provider = registry.get_payment_provider()
        if not verify_checkout_signature(
            body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature, provider.key_secret
        ):
            raise PaymentSignatureError()

        order = await self._orders.lock(order_id)
        if order is None or order.user_id != user_id:
            raise NotFoundError("Order not found.")
        attempt = await self._orders.payment_by_provider_order(order.id, body.razorpay_order_id)
        if attempt is None:
            raise PaymentMismatchError()
        if attempt.status == PaymentAttemptStatus.PAID.value:
            return order  # already verified (repeated call or webhook arrived first)

        payment = await _confirmed_payment(provider, body.razorpay_payment_id, attempt, order)
        await self._mark_paid(order, attempt, payment, now, actor=Actor.PAYMENT, note="Payment verified.")
        await commit_and_publish(self._session)
        return order

    # ----- Webhooks ----------------------------------------------------------------------------------------------

    async def handle_webhook(self, raw_body: bytes, signature: str | None, now: datetime) -> None:
        """Verifies, records and applies one gateway event. Redelivered events are recorded once and ignored after that.
        Any exception rolls back the event record too, so the gateway's retry is processed in full."""
        settings = get_settings()
        if settings.razorpay_webhook_secret is None:
            raise ServiceUnavailableError("Webhooks are not configured.")
        if not signature or not verify_webhook_signature(
            raw_body, signature, settings.razorpay_webhook_secret.get_secret_value()
        ):
            raise WebhookSignatureError()

        try:
            event: dict[str, Any] = json.loads(raw_body)
        except json.JSONDecodeError as exc:
            raise WebhookSignatureError() from exc
        event_type = str(event.get("event", ""))
        event_id = str(event.get("id") or _fallback_event_id(raw_body))

        recorded = await self._session.execute(
            insert(PaymentWebhookEvent)
            .values(
                id=uuid.uuid4(),
                provider=PROVIDER_NAME,
                event_id=event_id,
                event_type=event_type[:60],
                payload=event,
                received_at=now,
            )
            .on_conflict_do_nothing(index_elements=["event_id"])
            .returning(PaymentWebhookEvent.id)
        )
        if recorded.scalar_one_or_none() is None:
            logger.info("Duplicate payment webhook ignored: %s", event_id)
            return

        entity = _entity(event)
        if event_type == "payment.captured":
            await self._webhook_payment_captured(entity, now)
        elif event_type == "payment.failed":
            await self._webhook_payment_failed(entity, now)
        elif event_type == "refund.processed":
            await self._webhook_refund(entity, now, processed=True)
        elif event_type == "refund.failed":
            await self._webhook_refund(entity, now, processed=False)
        else:
            logger.debug("Payment webhook type not handled: %s", event_type)

        await self._session.execute(
            update(PaymentWebhookEvent).where(PaymentWebhookEvent.event_id == event_id).values(processed_at=now)
        )
        await commit_and_publish(self._session)

    async def _webhook_payment_captured(self, entity: dict[str, Any], now: datetime) -> None:
        provider_order_id = entity.get("order_id")
        if not provider_order_id:
            return
        attempt = await self._attempt_by_provider_order(provider_order_id)
        if attempt is None:
            raise WebhookRetryError()
        order = await self._orders.lock(attempt.order_id)
        if order is None:
            return
        if attempt.status == PaymentAttemptStatus.PAID.value:
            return
        if int(entity.get("amount", -1)) != to_paise(attempt.amount):
            logger.error("Captured amount does not match payment %s; not marking paid.", attempt.id)
            return
        payment = ProviderPayment(
            id=str(entity["id"]),
            provider_order_id=provider_order_id,
            amount_paise=int(entity["amount"]),
            currency=str(entity.get("currency", order.currency)),
            status="captured",
        )
        await self._mark_paid(order, attempt, payment, now, actor=Actor.PAYMENT, note="Payment captured.")

    async def _webhook_payment_failed(self, entity: dict[str, Any], now: datetime) -> None:
        provider_order_id = entity.get("order_id")
        if not provider_order_id:
            return
        attempt = await self._attempt_by_provider_order(provider_order_id)
        if attempt is None:
            raise WebhookRetryError()
        if attempt.status != PaymentAttemptStatus.CREATED.value:
            return
        # The order stays open: the customer can try again until the payment window closes.
        attempt.status = PaymentAttemptStatus.FAILED.value
        if entity.get("id"):
            attempt.provider_payment_id = str(entity["id"])[:64]
        attempt.failure_reason = str(entity.get("error_description") or "Payment failed.")[:200]

    async def _webhook_refund(self, entity: dict[str, Any], now: datetime, *, processed: bool) -> None:
        refund_id = entity.get("id")
        if not refund_id:
            return
        refund = await self._session.execute(select(Refund).where(Refund.provider_refund_id == str(refund_id)))
        refund_row = refund.scalar_one_or_none()
        if refund_row is None:
            raise WebhookRetryError()
        order = await self._orders.lock(refund_row.order_id)
        if order is None:
            return
        if not processed:
            refund_row.status = RefundStatus.FAILED.value
            refund_row.failure_reason = str(entity.get("error_description") or "Refund failed.")[:200]
            return
        if refund_row.status == RefundStatus.PROCESSED.value:
            return
        await self._complete_refund(order, refund_row, now, actor=Actor.PAYMENT)

    # ----- Shared steps ------------------------------------------------------------------------------------------

    async def _mark_paid(
        self,
        order: Order,
        attempt: Payment,
        payment: ProviderPayment,
        now: datetime,
        *,
        actor: Actor,
        note: str,
    ) -> None:
        attempt.status = PaymentAttemptStatus.PAID.value
        attempt.provider_payment_id = payment.id
        attempt.failure_reason = None
        order.payment_status = PaymentStatus.PAID.value

        current = OrderStatus(order.status)
        if current == OrderStatus.PENDING_PAYMENT:
            await transition(self._session, order, OrderStatus.PLACED, actor=actor, now=now, note=note)
        elif current in (OrderStatus.PAYMENT_FAILED, OrderStatus.CANCELLED, OrderStatus.REJECTED):
            # The money arrived after the order was closed and its food released. Refund it rather than cook it.
            await transition(
                self._session,
                order,
                OrderStatus.REFUND_PENDING,
                actor=Actor.PAYMENT,
                now=now,
                note="Payment received after the order was closed.",
            )
            await self.request_refund(order, now, reason="Order closed before payment was completed.")

    async def request_refund(self, order: Order, now: datetime, *, reason: str) -> None:
        """Asks the gateway to refund the full paid amount. Order must already be REFUND_PENDING.
        The gateway confirms asynchronously through refund.processed; synchronous success is applied at once."""
        payment = await self._orders.paid_attempt(order.id)
        if payment is None or payment.provider_payment_id is None:
            raise PaymentMismatchError()
        provider: PaymentProvider = registry.get_payment_provider()
        provider_refund = await provider.create_refund(
            payment.provider_payment_id,
            amount_paise=to_paise(order.total),
            receipt=order.order_number,
        )
        refund = Refund(
            order_id=order.id,
            payment_id=payment.id,
            provider_refund_id=provider_refund.id,
            amount=order.total,
            status=RefundStatus.PENDING.value,
            reason=reason[:200],
        )
        self._session.add(refund)
        order.payment_status = PaymentStatus.REFUND_PENDING.value
        await self._session.flush()
        if provider_refund.status == "processed":
            await self._complete_refund(order, refund, now, actor=Actor.PAYMENT)

    async def _complete_refund(self, order: Order, refund: Refund, now: datetime, *, actor: Actor) -> None:
        refund.status = RefundStatus.PROCESSED.value
        refund.failure_reason = None
        for attempt in order.payments:
            if attempt.status == PaymentAttemptStatus.PAID.value:
                attempt.status = PaymentAttemptStatus.REFUNDED.value
        order.payment_status = PaymentStatus.REFUNDED.value
        await transition(self._session, order, OrderStatus.REFUNDED, actor=actor, now=now, note="Refund processed.")

    async def _attempt_by_provider_order(self, provider_order_id: str) -> Payment | None:
        result = await self._session.execute(select(Payment).where(Payment.provider_order_id == provider_order_id))
        return result.scalar_one_or_none()


async def _confirmed_payment(
    provider: PaymentProvider, payment_id: str, attempt: Payment, order: Order
) -> ProviderPayment:
    """Fetches the payment from the gateway and checks it belongs to this order and this amount. Captures it when the
    account is set to authorise without capturing."""
    payment = await provider.fetch_payment(payment_id)
    if payment.provider_order_id != attempt.provider_order_id or payment.amount_paise != to_paise(order.total):
        raise PaymentMismatchError()
    if payment.status == "authorized":
        payment = await provider.capture_payment(payment_id, amount_paise=payment.amount_paise, currency=payment.currency)
    if payment.status != "captured":
        raise PaymentNotCapturedError()
    return payment


def _entity(event: dict[str, Any]) -> dict[str, Any]:
    payload = event.get("payload") or {}
    for key in ("payment", "refund", "order"):
        node = payload.get(key)
        if isinstance(node, dict) and isinstance(node.get("entity"), dict):
            return node["entity"]
    return {}


def _fallback_event_id(raw_body: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw_body).hexdigest()
