"""Signature rules from Razorpay. Pure functions, so they run without a database."""

import hashlib
import hmac

from app.integrations.payments.razorpay import verify_checkout_signature, verify_webhook_signature

SECRET = "key-secret-for-tests"


def _sign(message: bytes, key: str) -> str:
    return hmac.new(key.encode(), message, hashlib.sha256).hexdigest()


def test_checkout_signature_accepts_only_the_exact_order_and_payment_pair() -> None:
    signature = _sign(b"order_ABC|pay_XYZ", SECRET)
    assert verify_checkout_signature("order_ABC", "pay_XYZ", signature, SECRET)
    assert not verify_checkout_signature("order_ABC", "pay_OTHER", signature, SECRET)
    assert not verify_checkout_signature("order_ABC", "pay_XYZ", signature, "wrong-secret")
    assert not verify_checkout_signature("order_ABC", "pay_XYZ", "0" * 64, SECRET)


def test_webhook_signature_covers_the_exact_body() -> None:
    body = b'{"event":"payment.captured"}'
    signature = _sign(body, SECRET)
    assert verify_webhook_signature(body, signature, SECRET)
    assert not verify_webhook_signature(body + b" ", signature, SECRET)
    assert not verify_webhook_signature(body, signature, "another-secret")
