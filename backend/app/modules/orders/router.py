import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.orders.schemas import (
    CancelIn,
    CheckoutOut,
    OrderOut,
    OrderSummaryOut,
    PlaceOrderIn,
    PlaceOrderOut,
    VerifyPaymentIn,
)
from app.modules.orders.service import OrderService
from app.modules.users.models import User
from app.shared.clock import Now

router = APIRouter(prefix="/orders", tags=["orders"])

# Customers hold profile:read. Orders reuse it, as the cart does (see docs/AUTHENTICATION.md).
CUSTOMER = Depends(require_permissions(PermissionCode.PROFILE_READ))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=PlaceOrderOut, summary="Place an order from the cart")
async def place_order(body: PlaceOrderIn, session: DbSession, user: User = CUSTOMER, now: datetime = Now) -> PlaceOrderOut:
    return await OrderService(session).place(user, body, now)


@router.get("", response_model=list[OrderSummaryOut], summary="The signed-in customer's orders, newest first")
async def list_orders(
    session: DbSession,
    user: User = CUSTOMER,
    now: datetime = Now,
    limit: int = Query(default=20, ge=1, le=50),
) -> list[OrderSummaryOut]:
    return await OrderService(session).list_for_user(user, limit, now)


@router.get("/{order_id}", response_model=OrderOut, summary="One order with its status history")
async def get_order(order_id: uuid.UUID, session: DbSession, user: User = CUSTOMER, now: datetime = Now) -> OrderOut:
    return await OrderService(session).get_for_user(user, order_id, now)


@router.post("/{order_id}/cancel", response_model=OrderOut, summary="Cancel an order that the restaurant has not started")
async def cancel_order(
    order_id: uuid.UUID, body: CancelIn, session: DbSession, user: User = CUSTOMER, now: datetime = Now
) -> OrderOut:
    return await OrderService(session).cancel(user, order_id, body, now)


@router.post(
    "/{order_id}/payment-attempts",
    status_code=status.HTTP_201_CREATED,
    response_model=CheckoutOut,
    summary="Start another online payment attempt for an unpaid order",
)
async def retry_payment(order_id: uuid.UUID, session: DbSession, user: User = CUSTOMER, now: datetime = Now) -> CheckoutOut:
    return await OrderService(session).retry_payment(user, order_id, now)


@router.post(
    "/{order_id}/payments/razorpay/verify",
    response_model=OrderOut,
    summary="Confirm a Razorpay checkout with the gateway. The order is paid only after this succeeds.",
)
async def verify_payment(
    order_id: uuid.UUID, body: VerifyPaymentIn, session: DbSession, user: User = CUSTOMER, now: datetime = Now
) -> OrderOut:
    return await OrderService(session).verify_payment(user, order_id, body, now)
