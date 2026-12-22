"""Provider-neutral payment types. Order and payment modules depend on this file, never on a specific gateway."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ProviderOrder:
    id: str
    amount_paise: int
    currency: str


@dataclass(frozen=True)
class ProviderPayment:
    id: str
    provider_order_id: str | None
    amount_paise: int
    currency: str
    # Gateway status: created, authorized, captured, refunded or failed.
    status: str


@dataclass(frozen=True)
class ProviderRefund:
    id: str
    payment_id: str
    amount_paise: int
    # Gateway status: pending, processed or failed.
    status: str


class PaymentProvider(Protocol):
    name: str

    async def create_order(self, *, amount_paise: int, currency: str, receipt: str) -> ProviderOrder: ...

    async def fetch_payment(self, payment_id: str) -> ProviderPayment: ...

    async def capture_payment(self, payment_id: str, *, amount_paise: int, currency: str) -> ProviderPayment: ...

    async def create_refund(self, payment_id: str, *, amount_paise: int, receipt: str) -> ProviderRefund: ...
