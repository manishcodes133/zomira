"""Chooses the configured payment provider. Services call get_payment_provider(); tests replace it."""

from functools import lru_cache

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError
from app.integrations.payments.razorpay import RazorpayProvider


def online_payments_enabled() -> bool:
    settings = get_settings()
    return bool(settings.razorpay_key_id and settings.razorpay_key_secret)


def get_payment_provider() -> RazorpayProvider:
    if not online_payments_enabled():
        raise ServiceUnavailableError("Online payment is not available right now. Choose cash on delivery instead.")
    settings = get_settings()
    assert settings.razorpay_key_id is not None and settings.razorpay_key_secret is not None  # checked above
    return _razorpay(settings.razorpay_key_id, settings.razorpay_key_secret.get_secret_value(), settings.razorpay_api_base_url)


@lru_cache
def _razorpay(key_id: str, key_secret: str, base_url: str) -> RazorpayProvider:
    return RazorpayProvider(key_id, key_secret, base_url)
