"""Order placement, payments, webhooks, cancellations and restaurant actions, through the real HTTP API.

The payment gateway is replaced by FakeRazorpay, so no network calls are made and every gateway answer is chosen here.
"""

import dataclasses
import hashlib
import hmac
import json
from collections.abc import Callable, Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.integrations.payments import registry
from app.integrations.payments.base import ProviderOrder, ProviderPayment, ProviderRefund
from app.shared.clock import get_now
from tests.commerce_helpers import (
    CUSTOMER,
    OWNER,
    Shop,
    add_to_cart,
    build_shop,
    create_address,
    set_min_order,
    sign_up_customer,
)
from tests.helpers import insert_coupon, requires_database
from tests.test_discovery import MONDAY_1PM, catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_restaurants import csrf, sign_in, signup

pytestmark = requires_database

KEY_ID = "rzp_test_key"
KEY_SECRET = "test-key-secret"
WEBHOOK_SECRET = "test-webhook-secret"
ORDERS = "/api/orders"


class FakeRazorpay:
    """Stands in for the Razorpay gateway. The test decides what each gateway call answers."""

    name = "razorpay"
    key_id = KEY_ID
    key_secret = KEY_SECRET

    def __init__(self) -> None:
        self.orders: dict[str, ProviderOrder] = {}
        self.payments: dict[str, ProviderPayment] = {}
        self.refunds: dict[str, ProviderRefund] = {}
        self.refund_outcome = "pending"

    async def create_order(self, *, amount_paise: int, currency: str, receipt: str) -> ProviderOrder:
        order_id = f"order_{len(self.orders) + 1:04d}"
        self.orders[order_id] = ProviderOrder(order_id, amount_paise, currency)
        return self.orders[order_id]

    async def fetch_payment(self, payment_id: str) -> ProviderPayment:
        return self.payments[payment_id]

    async def capture_payment(self, payment_id: str, *, amount_paise: int, currency: str) -> ProviderPayment:
        captured = dataclasses.replace(self.payments[payment_id], status="captured")
        self.payments[payment_id] = captured
        return captured

    async def create_refund(self, payment_id: str, *, amount_paise: int, receipt: str) -> ProviderRefund:
        refund_id = f"rfnd_{len(self.refunds) + 1:04d}"
        self.refunds[refund_id] = ProviderRefund(refund_id, payment_id, amount_paise, self.refund_outcome)
        return self.refunds[refund_id]

    def pay(self, provider_order_id: str, *, status: str = "captured") -> str:
        """The customer pays the gateway order. Returns the payment id the gateway would report."""
        payment_id = f"pay_{len(self.payments) + 1:04d}"
        amount = self.orders[provider_order_id].amount_paise
        self.payments[payment_id] = ProviderPayment(payment_id, provider_order_id, amount, "INR", status)
        return payment_id


def checkout_signature(provider_order_id: str, payment_id: str) -> str:
    return hmac.new(KEY_SECRET.encode(), f"{provider_order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


@pytest.fixture
def gateway(monkeypatch: pytest.MonkeyPatch) -> FakeRazorpay:
    fake = FakeRazorpay()
    monkeypatch.setattr(registry, "get_payment_provider", lambda: fake)
    return fake


@pytest.fixture
def env() -> Iterator[Callable[..., None]]:
    """Sets environment variables for the settings object, then restores the defaults."""
    with pytest.MonkeyPatch.context() as mp:

        def set_env(**values: str) -> None:
            for name, value in values.items():
                mp.setenv(name.upper(), value)
            get_settings.cache_clear()

        yield set_env
    get_settings.cache_clear()


@pytest.fixture
def online_payments(env: Callable[..., None]) -> None:
    env(
        razorpay_key_id=KEY_ID,
        razorpay_key_secret=KEY_SECRET,
        razorpay_webhook_secret=WEBHOOK_SECRET,
    )


@pytest.fixture
def clock(pinned_clock: None) -> dict:  # type: ignore[type-arg]
    """A clock the test can move forward. Starts at the pinned Monday afternoon."""
    from app.main import app

    state = {"now": MONDAY_1PM}
    app.dependency_overrides[get_now] = lambda: state["now"]
    return state


# ----- helpers ----------------------------------------------------------------------------------------------------


def start(client: TestClient, catalog: tuple[str, str], *, quantity: int = 2) -> tuple[Shop, str]:
    """A restaurant with the customer signed in, one Butter Chicken in the cart and a delivery address."""
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"), quantity=quantity)
    return shop, create_address(client)


def place(client: TestClient, address: str, *, method: str = "cod", request_id: str = "request-0001", coupon: str | None = None):  # type: ignore[no-untyped-def]
    body: dict[str, object] = {"address_id": address, "payment_method": method, "client_request_id": request_id}
    if coupon is not None:
        body["coupon_code"] = coupon
    return client.post(ORDERS, json=body, headers=csrf(client))


def order_detail(client: TestClient, order_id: str) -> dict:  # type: ignore[type-arg]
    response = client.get(f"{ORDERS}/{order_id}")
    assert response.status_code == 200, response.text
    return response.json()


def cart_lines(client: TestClient) -> list:  # type: ignore[type-arg]
    return client.get("/api/cart").json()["lines"]


def set_stock(client: TestClient, shop: Shop, dish: str, quantity: int) -> None:
    response = client.put(
        f"/api/restaurants/{shop.restaurant_id}/menu/items/{shop.item(dish)}/inventory",
        json={"quantity": quantity},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.text


def post_webhook(client: TestClient, body: bytes, signature: str | None) -> object:
    """Razorpay sends no session cookies, so the request is made without them (CSRF applies only to cookie sessions)."""
    saved = dict(client.cookies)
    client.cookies.clear()
    headers = {"Content-Type": "application/json"}
    if signature is not None:
        headers["X-Razorpay-Signature"] = signature
    try:
        return client.post("/api/payments/razorpay/webhook", content=body, headers=headers)
    finally:
        client.cookies.update(saved)


def sign_webhook(client: TestClient, event: dict) -> object:  # type: ignore[type-arg]
    body = json.dumps(event).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return post_webhook(client, body, signature)


def payment_event(event_id: str, event_type: str, entity: dict) -> dict:  # type: ignore[type-arg]
    key = "refund" if event_type.startswith("refund") else "payment"
    return {"id": event_id, "event": event_type, "payload": {key: {"entity": entity}}}


# ----- cash on delivery ------------------------------------------------------------------------------------------


def test_cod_order_is_placed_and_the_cart_is_emptied(client: TestClient, catalog: tuple[str, str]) -> None:
    _, address = start(client, catalog)

    response = place(client, address)
    assert response.status_code == 201, response.text
    body = response.json()
    order = body["order"]
    assert body["checkout"] is None
    assert order["status"] == "placed"
    assert order["payment_method"] == "cod"
    assert order["payment_status"] == "cod_due"
    assert order["order_number"].startswith("ZM")
    assert order["totals"]["total"] == "672.00"
    assert order["items"][0]["name"] == "Butter Chicken"
    assert order["items"][0]["quantity"] == 2
    assert order["items"][0]["line_total"] == "640.00"
    assert order["address"]["city"] == "Mumbai"
    assert [event["to_status"] for event in order["history"]] == ["placed"]
    assert order["can_cancel"] is True
    assert cart_lines(client) == []


def test_repeating_a_checkout_request_returns_the_same_order(client: TestClient, catalog: tuple[str, str]) -> None:
    _, address = start(client, catalog)

    first = place(client, address, request_id="double-click-001").json()["order"]
    # The cart is empty now, but a repeat of the same attempt must still return the order, not an error.
    second = place(client, address, request_id="double-click-001")
    assert second.status_code == 201, second.text
    assert second.json()["order"]["id"] == first["id"]
    assert len(client.get(ORDERS).json()) == 1


def test_checkout_is_refused_while_the_restaurant_is_below_its_minimum(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    set_min_order(client, shop, "1000.00")
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    address = create_address(client)

    response = place(client, address)
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "checkout_blocked"
    assert [issue["code"] for issue in error["details"]] == ["below_minimum"]
    assert len(cart_lines(client)) == 1  # nothing was taken from the cart


def test_cash_on_delivery_is_refused_above_the_limit(client: TestClient, catalog: tuple[str, str], env: Callable[..., None]) -> None:
    _, address = start(client, catalog)
    env(cod_max_amount="100.00")

    response = place(client, address)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "cod_unavailable"


def test_stock_is_reserved_and_given_back_when_a_cod_order_is_cancelled(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    set_stock(client, shop, "Butter Chicken", 3)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    address = create_address(client)
    order = place(client, address, request_id="stock-request-1").json()["order"]

    add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    sold_out = place(client, address, request_id="stock-request-2")
    assert sold_out.status_code == 409
    assert sold_out.json()["error"]["code"] == "item_unavailable"
    assert "Only 1" in sold_out.json()["error"]["message"]

    cancelled = client.post(f"{ORDERS}/{order['id']}/cancel", json={"reason": "Changed my mind"}, headers=csrf(client))
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["payment_status"] == "not_paid"
    assert cancelled.json()["cancellation_reason"] == "Changed my mind"

    retry = place(client, address, request_id="stock-request-3")
    assert retry.status_code == 201, retry.text


def test_a_coupon_with_a_usage_limit_is_used_up_and_released_by_cancellation(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    insert_coupon("ONCEONLY", discount_type="flat", value="50", usage_limit=1)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    first_address = create_address(client)
    first = place(client, first_address, request_id="coupon-first", coupon="ONCEONLY")
    assert first.status_code == 201, first.text
    assert first.json()["order"]["coupon_code"] == "ONCEONLY"
    assert first.json()["order"]["totals"]["discount"] == "50.00"

    signup(client, "second@example.com")
    add_to_cart(client, shop.item("Butter Chicken"))
    second_address = create_address(client)
    used_up = place(client, second_address, request_id="coupon-second", coupon="ONCEONLY")
    assert used_up.status_code == 422
    assert used_up.json()["error"]["details"] == {"reason": "exhausted"}

    sign_in(client, CUSTOMER)
    cancelled = client.post(f"{ORDERS}/{first.json()['order']['id']}/cancel", json={}, headers=csrf(client))
    assert cancelled.status_code == 200, cancelled.text

    sign_in(client, "second@example.com")
    retry = place(client, second_address, request_id="coupon-third", coupon="ONCEONLY")
    assert retry.status_code == 201, retry.text


def test_customer_cannot_cancel_once_the_restaurant_has_confirmed(client: TestClient, catalog: tuple[str, str]) -> None:
    shop, address = start(client, catalog)
    order = place(client, address).json()["order"]

    sign_in(client, OWNER)
    response = client.post(
        f"/api/restaurants/{shop.restaurant_id}/orders/{order['id']}/status",
        json={"to_status": "confirmed"},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "confirmed"

    sign_in(client, CUSTOMER)
    cancel = client.post(f"{ORDERS}/{order['id']}/cancel", json={}, headers=csrf(client))
    assert cancel.status_code == 409
    assert cancel.json()["error"]["code"] == "invalid_transition"


# ----- restaurant actions -----------------------------------------------------------------------------------------


def test_restaurant_moves_an_order_through_its_preparation_steps(client: TestClient, catalog: tuple[str, str]) -> None:
    shop, address = start(client, catalog)
    order = place(client, address).json()["order"]
    url = f"/api/restaurants/{shop.restaurant_id}/orders"

    sign_in(client, OWNER)
    listed = client.get(url, params={"status": "placed"}).json()
    assert [entry["id"] for entry in listed] == [order["id"]]

    for step in ("confirmed", "preparing", "ready_for_pickup"):
        response = client.post(f"{url}/{order['id']}/status", json={"to_status": step}, headers=csrf(client))
        assert response.status_code == 200, response.text
        assert response.json()["status"] == step

    skipped = client.post(f"{url}/{order['id']}/status", json={"to_status": "confirmed"}, headers=csrf(client))
    assert skipped.status_code == 409
    assert skipped.json()["error"]["code"] == "invalid_transition"


def test_restaurant_rejection_of_a_cod_order_gives_stock_back(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    set_stock(client, shop, "Butter Chicken", 2)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    address = create_address(client)
    order = place(client, address, request_id="reject-request-1").json()["order"]

    sign_in(client, OWNER)
    rejected = client.post(
        f"/api/restaurants/{shop.restaurant_id}/orders/{order['id']}/status",
        json={"to_status": "rejected", "reason": "Kitchen closed early"},
        headers=csrf(client),
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["cancellation_reason"] == "Kitchen closed early"

    sign_in(client, CUSTOMER)
    add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    assert place(client, address, request_id="reject-request-2").status_code == 201


def test_customers_and_other_restaurants_cannot_see_or_change_an_order(client: TestClient, catalog: tuple[str, str]) -> None:
    shop, address = start(client, catalog)
    order = place(client, address).json()["order"]

    signup(client, "stranger@example.com")
    assert client.get(f"{ORDERS}/{order['id']}").status_code == 404
    assert client.post(f"{ORDERS}/{order['id']}/cancel", json={}, headers=csrf(client)).status_code == 404

    # Someone who is not a member of the restaurant gets 404, the same as for a restaurant that does not exist.
    response = client.post(
        f"/api/restaurants/{shop.restaurant_id}/orders/{order['id']}/status",
        json={"to_status": "confirmed"},
        headers=csrf(client),
    )
    assert response.status_code == 404


# ----- online payment ---------------------------------------------------------------------------------------------


def test_online_order_is_paid_only_after_the_gateway_confirms_the_payment(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None
) -> None:
    _, address = start(client, catalog)

    response = place(client, address, method="razorpay", request_id="online-request-1")
    assert response.status_code == 201, response.text
    body = response.json()
    order = body["order"]
    assert order["status"] == "pending_payment"
    assert order["payment_status"] == "pending"
    assert order["can_retry_payment"] is True
    checkout = body["checkout"]
    assert checkout["provider_order_id"] == "order_0001"
    assert checkout["amount_paise"] == 67200
    assert checkout["key_id"] == KEY_ID
    assert "secret" not in json.dumps(checkout).lower()

    # A forged or wrong signature changes nothing.
    forged = client.post(
        f"{ORDERS}/{order['id']}/payments/razorpay/verify",
        json={
            "razorpay_order_id": checkout["provider_order_id"],
            "razorpay_payment_id": "pay_0001",
            "razorpay_signature": "a" * 64,
        },
        headers=csrf(client),
    )
    assert forged.status_code == 400
    assert forged.json()["error"]["code"] == "payment_signature_invalid"
    assert order_detail(client, order["id"])["status"] == "pending_payment"

    payment_id = gateway.pay(checkout["provider_order_id"])
    verified = client.post(
        f"{ORDERS}/{order['id']}/payments/razorpay/verify",
        json={
            "razorpay_order_id": checkout["provider_order_id"],
            "razorpay_payment_id": payment_id,
            "razorpay_signature": checkout_signature(checkout["provider_order_id"], payment_id),
        },
        headers=csrf(client),
    )
    assert verified.status_code == 200, verified.text
    paid = verified.json()
    assert paid["status"] == "placed"
    assert paid["payment_status"] == "paid"
    assert paid["placed_at"] is not None
    assert [event["to_status"] for event in paid["history"]] == ["pending_payment", "placed"]

    again = client.post(
        f"{ORDERS}/{order['id']}/payments/razorpay/verify",
        json={
            "razorpay_order_id": checkout["provider_order_id"],
            "razorpay_payment_id": payment_id,
            "razorpay_signature": checkout_signature(checkout["provider_order_id"], payment_id),
        },
        headers=csrf(client),
    )
    assert again.status_code == 200
    assert again.json()["status"] == "placed"


def test_verification_rejects_a_payment_that_was_not_captured(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None
) -> None:
    _, address = start(client, catalog)
    order = place(client, address, method="razorpay", request_id="uncaptured-1").json()
    provider_order_id = order["checkout"]["provider_order_id"]
    payment_id = gateway.pay(provider_order_id, status="failed")

    response = client.post(
        f"{ORDERS}/{order['order']['id']}/payments/razorpay/verify",
        json={
            "razorpay_order_id": provider_order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": checkout_signature(provider_order_id, payment_id),
        },
        headers=csrf(client),
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "payment_not_captured"
    assert order_detail(client, order["order"]["id"])["status"] == "pending_payment"


def test_webhooks_are_verified_and_applied_once(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None
) -> None:
    _, address = start(client, catalog)
    order = place(client, address, method="razorpay", request_id="webhook-1").json()
    provider_order_id = order["checkout"]["provider_order_id"]
    payment_id = gateway.pay(provider_order_id)
    event = payment_event(
        "evt_captured_1",
        "payment.captured",
        {"id": payment_id, "order_id": provider_order_id, "amount": 67200, "currency": "INR", "status": "captured"},
    )

    unsigned = post_webhook(client, json.dumps(event).encode(), None)
    assert unsigned.status_code == 400
    assert unsigned.json()["error"]["code"] == "invalid_webhook_signature"

    assert sign_webhook(client, event).status_code == 200
    assert sign_webhook(client, event).status_code == 200  # redelivery is acknowledged and ignored

    detail = order_detail(client, order["order"]["id"])
    assert detail["status"] == "placed"
    assert [event["to_status"] for event in detail["history"]] == ["pending_payment", "placed"]


def test_webhook_for_an_order_not_yet_saved_asks_the_gateway_to_retry(
    client: TestClient, catalog: tuple[str, str], online_payments: None
) -> None:
    event = payment_event("evt_unknown", "payment.captured", {"id": "pay_x", "order_id": "order_missing", "amount": 100})
    response = sign_webhook(client, event)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "webhook_retry"


def test_failed_payment_keeps_the_order_open_for_another_attempt(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None
) -> None:
    _, address = start(client, catalog)
    order = place(client, address, method="razorpay", request_id="failed-1").json()
    provider_order_id = order["checkout"]["provider_order_id"]
    payment_id = gateway.pay(provider_order_id, status="failed")

    failed = payment_event(
        "evt_failed_1",
        "payment.failed",
        {"id": payment_id, "order_id": provider_order_id, "error_description": "Card declined"},
    )
    assert sign_webhook(client, failed).status_code == 200

    detail = order_detail(client, order["order"]["id"])
    assert detail["status"] == "pending_payment"
    assert detail["payments"][0]["status"] == "failed"
    assert detail["payments"][0]["failure_reason"] == "Card declined"
    assert detail["can_retry_payment"] is True

    retry = client.post(f"{ORDERS}/{order['order']['id']}/payment-attempts", headers=csrf(client))
    assert retry.status_code == 201, retry.text
    assert retry.json()["provider_order_id"] == "order_0002"


def test_unpaid_order_is_closed_after_the_payment_window_and_its_stock_returns(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None, clock: dict  # type: ignore[type-arg]
) -> None:
    shop = build_shop(client, catalog)
    set_stock(client, shop, "Butter Chicken", 2)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    address = create_address(client)
    order = place(client, address, method="razorpay", request_id="expiry-1").json()["order"]
    assert order["pending_expires_at"] is not None

    clock["now"] = MONDAY_1PM + timedelta(minutes=20)
    closed = order_detail(client, order["id"])
    assert closed["status"] == "payment_failed"
    assert closed["payment_status"] == "not_paid"
    assert closed["can_retry_payment"] is False

    add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    assert place(client, address, request_id="expiry-2").status_code == 201


def test_a_payment_that_arrives_after_the_order_closed_is_refunded(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None, clock: dict  # type: ignore[type-arg]
) -> None:
    _, address = start(client, catalog)
    order = place(client, address, method="razorpay", request_id="late-request-1").json()
    provider_order_id = order["checkout"]["provider_order_id"]
    clock["now"] = MONDAY_1PM + timedelta(minutes=20)
    assert order_detail(client, order["order"]["id"])["status"] == "payment_failed"

    payment_id = gateway.pay(provider_order_id)
    event = payment_event(
        "evt_late_1",
        "payment.captured",
        {"id": payment_id, "order_id": provider_order_id, "amount": 67200, "currency": "INR", "status": "captured"},
    )
    assert sign_webhook(client, event).status_code == 200

    detail = order_detail(client, order["order"]["id"])
    assert detail["status"] == "refund_pending"
    assert detail["refunds"][0]["status"] == "pending"
    assert len(gateway.refunds) == 1


def test_cancelling_a_paid_order_refunds_it_when_the_gateway_confirms(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None
) -> None:
    _, address = start(client, catalog)
    order = place(client, address, method="razorpay", request_id="refund-1").json()
    provider_order_id = order["checkout"]["provider_order_id"]
    payment_id = gateway.pay(provider_order_id)
    client.post(
        f"{ORDERS}/{order['order']['id']}/payments/razorpay/verify",
        json={
            "razorpay_order_id": provider_order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": checkout_signature(provider_order_id, payment_id),
        },
        headers=csrf(client),
    )

    cancelled = client.post(f"{ORDERS}/{order['order']['id']}/cancel", json={}, headers=csrf(client)).json()
    assert cancelled["status"] == "refund_pending"
    assert cancelled["payment_status"] == "refund_pending"
    assert cancelled["refunds"][0]["status"] == "pending"
    assert len(gateway.refunds) == 1

    refund_id = next(iter(gateway.refunds))
    done = payment_event(
        "evt_refund_1",
        "refund.processed",
        {"id": refund_id, "payment_id": payment_id, "amount": 67200, "status": "processed"},
    )
    assert sign_webhook(client, done).status_code == 200
    final = order_detail(client, order["order"]["id"])
    assert final["status"] == "refunded"
    assert final["payment_status"] == "refunded"
    assert final["refunds"][0]["status"] == "processed"
    assert final["payments"][-1]["status"] == "refunded"


def test_online_payment_is_unavailable_until_razorpay_is_configured(client: TestClient, catalog: tuple[str, str]) -> None:
    _, address = start(client, catalog)
    response = place(client, address, method="razorpay", request_id="no-keys-1")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert cart_lines(client) != []  # nothing was saved, so the cart is untouched
