from datetime import datetime

from fastapi import APIRouter, Request

from app.api.deps import DbSession
from app.modules.orders.payments import PaymentService
from app.shared.clock import Now

# Gateway calls. No session cookie and no CSRF token: the signature header is the only proof of origin.
router = APIRouter(prefix="/payments/razorpay", tags=["payments"])


@router.post("/webhook", summary="Razorpay webhook. Authenticated by the X-Razorpay-Signature header.")
async def razorpay_webhook(request: Request, session: DbSession, now: datetime = Now) -> dict[str, str]:
    raw = await request.body()
    await PaymentService(session).handle_webhook(raw, request.headers.get("X-Razorpay-Signature"), now)
    return {"status": "ok"}
