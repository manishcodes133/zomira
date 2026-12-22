"""Razorpay gateway: REST calls and the two signature checks Razorpay defines.

Only the standard library is used for HTTP, so no SDK is added. Blocking calls run in a worker thread.
Signature checks are pure functions and are unit-tested directly.
"""

import asyncio
import base64
import hashlib
import hmac
import json
from typing import Any
from urllib import error, request

from app.core.exceptions import AppError
from app.integrations.payments.base import ProviderOrder, ProviderPayment, ProviderRefund

REQUEST_TIMEOUT_SECONDS = 10


class PaymentProviderError(AppError):
    status_code = 502
    code = "payment_provider_error"

    def __init__(self, message: str = "The payment provider could not complete the request. Please try again.") -> None:
        super().__init__(message)


def verify_checkout_signature(order_id: str, payment_id: str, signature: str, key_secret: str) -> bool:
    """Checkout signature: HMAC-SHA256 of "order_id|payment_id" with the key secret, sent back by the browser."""
    expected = hmac.new(key_secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(body: bytes, signature: str, webhook_secret: str) -> bool:
    """Webhook signature: HMAC-SHA256 of the raw request body with the webhook secret (not the API key secret)."""
    expected = hmac.new(webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


class RazorpayProvider:
    name = "razorpay"

    def __init__(self, key_id: str, key_secret: str, base_url: str) -> None:
        self._key_id = key_id
        self._key_secret = key_secret
        self._base_url = base_url.rstrip("/")

    @property
    def key_id(self) -> str:
        return self._key_id

    @property
    def key_secret(self) -> str:
        return self._key_secret

    async def create_order(self, *, amount_paise: int, currency: str, receipt: str) -> ProviderOrder:
        data = await self._call("POST", "/orders", {"amount": amount_paise, "currency": currency, "receipt": receipt})
        return ProviderOrder(id=data["id"], amount_paise=int(data["amount"]), currency=data["currency"])

    async def fetch_payment(self, payment_id: str) -> ProviderPayment:
        return _payment(await self._call("GET", f"/payments/{payment_id}"))

    async def capture_payment(self, payment_id: str, *, amount_paise: int, currency: str) -> ProviderPayment:
        data = await self._call("POST", f"/payments/{payment_id}/capture", {"amount": amount_paise, "currency": currency})
        return _payment(data)

    async def create_refund(self, payment_id: str, *, amount_paise: int, receipt: str) -> ProviderRefund:
        data = await self._call("POST", f"/payments/{payment_id}/refund", {"amount": amount_paise, "notes": {"receipt": receipt}})
        return ProviderRefund(
            id=data["id"],
            payment_id=data["payment_id"],
            amount_paise=int(data["amount"]),
            status=data["status"],
        )

    async def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        return await asyncio.to_thread(self._sync_call, method, path, body)

    def _sync_call(self, method: str, path: str, body: dict[str, Any] | None) -> dict[str, Any]:
        data = json.dumps(body).encode() if body is not None else None
        token = base64.b64encode(f"{self._key_id}:{self._key_secret}".encode()).decode()
        req = request.Request(
            f"{self._base_url}{path}",
            data=data,
            method=method,
            headers={"Authorization": f"Basic {token}", "Content-Type": "application/json"},
        )
        try:
            with request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode())
        except error.HTTPError as exc:
            # Gateway error bodies are logged by the caller's exception handler only; never returned to clients.
            raise PaymentProviderError() from exc
        except (error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise PaymentProviderError() from exc


def _payment(data: dict[str, Any]) -> ProviderPayment:
    return ProviderPayment(
        id=data["id"],
        provider_order_id=data.get("order_id"),
        amount_paise=int(data["amount"]),
        currency=data["currency"],
        status=data["status"],
    )
