"""Delivery partners: applications, approval, availability, offers, pickup, delivery and cash on delivery.

Real HTTP calls. The clock fixture from test_orders moves time forward for timeouts.
"""

import asyncio
from collections.abc import Callable
from datetime import timedelta

import psycopg
from fastapi.testclient import TestClient

from tests.commerce_helpers import CUSTOMER, OWNER, Shop, add_to_cart, build_shop, create_address, sign_up_customer
from tests.helpers import TEST_PASSWORD, requires_database, sync_database_url
from tests.test_discovery import catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_orders import clock, env, place  # noqa: F401  (fixtures)
from tests.test_restaurants import csrf, sign_in, signup

pytestmark = requires_database

PARTNER_NEAR = "rider-near@example.com"
PARTNER_FAR = "rider-far@example.com"
PARTNER_NEW = "rider-new@example.com"
ADMIN = "delivery-ops@example.com"
RESTAURANT_LAT, RESTAURANT_LON = 12.9716, 77.5946
NEAR = (12.9750, 77.5950)  # about 0.4 km away
FAR = (13.0500, 77.6500)  # about 11 km away, outside the 10 km radius


def partner_url(suffix: str = "") -> str:
    return f"/api/delivery{suffix}"


def apply_as_partner(client: TestClient, email: str, city: str = "Bengaluru") -> str:
    signup(client, email)
    sign_in(client, email)
    response = client.post(
        partner_url("/partner"),
        json={"vehicle_type": "scooter", "vehicle_number": "ka01ab1234", "city": city},
        headers=csrf(client),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def approve(client: TestClient, partner_id: str) -> None:
    ensure_admin()
    sign_in(client, ADMIN)
    response = client.post(f"/api/admin/delivery-partners/{partner_id}/approve", headers=csrf(client))
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"


def ensure_admin() -> None:
    """Creates the platform administrator once per test; later calls find the account and do nothing."""
    from app.cli import _create_super_admin

    asyncio.run(_create_super_admin(ADMIN, "Ops Admin", TEST_PASSWORD))


def onboard(client: TestClient, email: str, location: tuple[float, float] | None = None) -> str:
    """An approved partner who is online, optionally with a location. Leaves the partner signed in."""
    partner_id = apply_as_partner(client, email)
    approve(client, partner_id)
    sign_in(client, email)
    go(client, online=True)
    if location is not None:
        share(client, location)
    return partner_id


def go(client: TestClient, *, online: bool) -> None:
    response = client.post(partner_url("/partner/availability"), json={"online": online}, headers=csrf(client))
    assert response.status_code == 200, response.text


def share(client: TestClient, location: tuple[float, float]) -> None:
    response = client.post(
        partner_url("/partner/location"),
        json={"latitude": location[0], "longitude": location[1]},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.text


def offers(client: TestClient) -> list[dict]:  # type: ignore[type-arg]
    response = client.get(partner_url("/offers"))
    assert response.status_code == 200, response.text
    return response.json()


def restaurant_url(shop_id: str, suffix: str = "") -> str:
    return f"/api/restaurants/{shop_id}/orders{suffix}"


def set_restaurant_location(shop: Shop) -> None:
    with psycopg.connect(sync_database_url(), autocommit=True) as conn:
        conn.execute(
            "UPDATE restaurants SET latitude = %s, longitude = %s WHERE id = %s",
            (RESTAURANT_LAT, RESTAURANT_LON, shop.restaurant_id),
        )


def advance(client: TestClient, shop_id: str, order_id: str, to_status: str) -> None:
    response = client.post(restaurant_url(shop_id, f"/{order_id}/status"), json={"to_status": to_status}, headers=csrf(client))
    assert response.status_code == 200, response.text


def place_and_prepare_order(client: TestClient, catalog: tuple[str, str], *, method: str = "cod", request_id: str = "delivery-0001") -> tuple[Shop, str]:  # noqa: F811
    """Customer places an order; the owner confirms and prepares it. Leaves the owner signed in."""
    shop = build_shop(client, catalog)
    set_restaurant_location(shop)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"), quantity=1)
    address = create_address(client)
    order_id = place(client, address, method=method, request_id=request_id).json()["order"]["id"]
    sign_in(client, OWNER)
    advance(client, shop.restaurant_id, order_id, "confirmed")
    advance(client, shop.restaurant_id, order_id, "preparing")
    return shop, order_id


def mark_ready(client: TestClient, shop: Shop, order_id: str) -> None:
    sign_in(client, OWNER)
    advance(client, shop.restaurant_id, order_id, "ready_for_pickup")


def order_status(client: TestClient, order_id: str) -> dict:  # type: ignore[type-arg]
    sign_in(client, CUSTOMER)
    return client.get(f"/api/orders/{order_id}").json()


def delivery_status(order_id: str) -> str:
    with psycopg.connect(sync_database_url(), autocommit=True) as conn:
        row = conn.execute("SELECT status FROM deliveries WHERE order_id = %s", (order_id,)).fetchone()
    assert row is not None
    return row[0]


def test_an_applicant_must_be_approved_before_working(client: TestClient) -> None:
    partner_id = apply_as_partner(client, PARTNER_NEW)
    profile = client.get(partner_url("/partner")).json()
    assert profile["status"] == "pending_review"

    blocked = client.post(partner_url("/partner/availability"), json={"online": True}, headers=csrf(client))
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "forbidden"  # no delivery:work until approved

    again = client.post(partner_url("/partner"), json={"vehicle_type": "car", "city": "Pune"}, headers=csrf(client))
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_registered"

    approve(client, partner_id)
    sign_in(client, PARTNER_NEW)
    go(client, online=True)
    assert client.get(partner_url("/partner")).json()["availability"] == "online"


def test_the_nearest_partner_gets_the_order_and_the_customer_is_paid_on_delivery(
    client: TestClient, catalog: tuple[str, str]  # noqa: F811
) -> None:
    shop, order_id = place_and_prepare_order(client, catalog)
    onboard(client, PARTNER_NEAR, NEAR)
    onboard(client, PARTNER_FAR, FAR)

    mark_ready(client, shop, order_id)
    assert delivery_status(order_id) == "offered"

    sign_in(client, PARTNER_FAR)
    assert offers(client) == []  # the far partner is outside the radius

    sign_in(client, PARTNER_NEAR)
    (offer,) = offers(client)
    assert offer["restaurant_name"] == "Spice Route"
    assert offer["distance_km"] is not None and float(offer["distance_km"]) < 1
    accepted = client.post(partner_url(f"/offers/{offer['id']}/accept"), headers=csrf(client))
    assert accepted.status_code == 200, accepted.text
    body = accepted.json()
    assert body["status"] == "assigned"
    assert body["customer"]["line1"] == "12 MG Road"  # shown only once the partner holds the order
    assert body["customer_phone"]

    # Nobody else can take it now, and the far partner never sees it.
    assert offers(client) == []
    pickup = partner_url(f"/deliveries/{body['id']}")
    assert client.post(pickup + "/pickup", headers=csrf(client)).json()["status"] == "picked_up"
    assert client.post(pickup + "/start", headers=csrf(client)).json()["status"] == "out_for_delivery"

    unpaid = client.post(pickup + "/complete", json={"cash_collected": False}, headers=csrf(client))
    assert unpaid.status_code == 422
    assert unpaid.json()["error"]["code"] == "cash_not_collected"

    done = client.post(pickup + "/complete", json={"cash_collected": True}, headers=csrf(client))
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "delivered"
    assert done.json()["cod_collected_at"] is not None
    assert done.json()["customer"] is None  # no customer details once delivered

    order = order_status(client, order_id)
    assert order["status"] == "delivered"
    assert order["payment_status"] == "paid"
    assert [event["to_status"] for event in order["history"]][-3:] == ["picked_up", "out_for_delivery", "delivered"]

    sign_in(client, PARTNER_NEAR)
    history = client.get(partner_url("/deliveries")).json()
    assert [d["status"] for d in history] == ["delivered"]
    stats = client.get(partner_url("/stats")).json()
    assert stats["delivered_total"] == 1
    assert float(stats["cod_collected_total"]) == float(done.json()["cod_amount"])


def test_declining_moves_the_order_to_the_next_partner_and_not_back_to_the_same_one(
    client: TestClient, catalog: tuple[str, str]  # noqa: F811
) -> None:
    shop, order_id = place_and_prepare_order(client, catalog, request_id="delivery-decline")
    onboard(client, PARTNER_NEAR, NEAR)
    onboard(client, PARTNER_FAR, (12.9800, 77.6000))  # farther than NEAR, but inside the radius
    mark_ready(client, shop, order_id)

    sign_in(client, PARTNER_NEAR)
    (offer,) = offers(client)
    declined = client.post(partner_url(f"/offers/{offer['id']}/decline"), headers=csrf(client))
    assert declined.status_code == 204

    stale = client.post(partner_url(f"/offers/{offer['id']}/accept"), headers=csrf(client))
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "offer_closed"

    sign_in(client, PARTNER_FAR)
    (next_offer,) = offers(client)
    assert next_offer["delivery_id"] == offer["delivery_id"]


def test_an_unanswered_offer_expires_and_moves_on(
    client: TestClient, catalog: tuple[str, str], clock: dict  # type: ignore[type-arg]  # noqa: F811
) -> None:
    shop, order_id = place_and_prepare_order(client, catalog, request_id="delivery-timeout")
    onboard(client, PARTNER_NEAR, NEAR)
    mark_ready(client, shop, order_id)
    assert delivery_status(order_id) == "offered"

    # Nobody else is online yet. When the first partner ignores the offer, a partner coming online picks it up.
    clock["now"] = clock["now"] + timedelta(minutes=5)
    onboard(client, PARTNER_FAR, (12.9800, 77.6000))
    sign_in(client, PARTNER_FAR)
    (offer,) = offers(client)  # the expired offer is swept and the far partner is offered the order
    assert delivery_status(order_id) == "offered"

    sign_in(client, PARTNER_NEAR)
    assert offers(client) == []
    late_accept = client.post(partner_url(f"/offers/{offer['id']}/accept"), headers=csrf(client))
    assert late_accept.status_code == 404  # the offer belongs to the other partner


def test_a_ready_order_waits_while_nobody_is_online(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, order_id = place_and_prepare_order(client, catalog, request_id="delivery-waiting")
    mark_ready(client, shop, order_id)
    assert delivery_status(order_id) == "searching"

    onboard(client, PARTNER_NEAR, NEAR)  # coming online offers the waiting delivery
    (offer,) = offers(client)
    assert offer["restaurant_name"] == "Spice Route"
    assert delivery_status(order_id) == "offered"


def test_running_out_of_offers_marks_the_delivery_as_failed(
    client: TestClient, catalog: tuple[str, str], clock: dict, env  # type: ignore[type-arg]  # noqa: F811
) -> None:
    env(delivery_max_offers="1")
    shop, order_id = place_and_prepare_order(client, catalog, request_id="delivery-failed")
    onboard(client, PARTNER_NEAR, NEAR)
    mark_ready(client, shop, order_id)
    clock["now"] = clock["now"] + timedelta(minutes=5)
    sign_in(client, PARTNER_NEAR)
    assert offers(client) == []
    assert delivery_status(order_id) == "assignment_failed"


def test_giving_back_an_assigned_delivery_returns_it_to_the_search(
    client: TestClient, catalog: tuple[str, str]  # noqa: F811
) -> None:
    shop, order_id = place_and_prepare_order(client, catalog, request_id="delivery-release")
    onboard(client, PARTNER_NEAR, NEAR)
    mark_ready(client, shop, order_id)
    sign_in(client, PARTNER_NEAR)
    (offer,) = offers(client)
    assigned = client.post(partner_url(f"/offers/{offer['id']}/accept"), headers=csrf(client)).json()

    released = client.post(partner_url(f"/deliveries/{assigned['id']}/release"), json={"reason": "Bike broke down"}, headers=csrf(client))
    assert released.status_code == 200, released.text
    assert released.json()["status"] == "searching"
    assert released.json()["history"][-1]["note"] == "Bike broke down"
    assert offers(client) == []  # the partner who gave it back is not offered it again


def test_other_partners_cannot_see_or_move_a_delivery(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, order_id = place_and_prepare_order(client, catalog, request_id="delivery-private")
    onboard(client, PARTNER_NEAR, NEAR)
    mark_ready(client, shop, order_id)
    sign_in(client, PARTNER_NEAR)
    (offer,) = offers(client)
    assigned = client.post(partner_url(f"/offers/{offer['id']}/accept"), headers=csrf(client)).json()

    onboard(client, PARTNER_FAR, FAR)
    assert client.get(partner_url(f"/deliveries/{assigned['id']}")).status_code == 404
    assert client.post(partner_url(f"/deliveries/{assigned['id']}/pickup"), headers=csrf(client)).status_code == 404


def test_order_moves_on_only_in_the_right_order(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, order_id = place_and_prepare_order(client, catalog, request_id="delivery-order")
    onboard(client, PARTNER_NEAR, NEAR)
    mark_ready(client, shop, order_id)
    sign_in(client, PARTNER_NEAR)
    (offer,) = offers(client)
    assigned = client.post(partner_url(f"/offers/{offer['id']}/accept"), headers=csrf(client)).json()

    too_soon = client.post(partner_url(f"/deliveries/{assigned['id']}/start"), headers=csrf(client))
    assert too_soon.status_code == 409
    assert too_soon.json()["error"]["code"] == "invalid_delivery_transition"

    # A partner cannot give the order back once it has been picked up.
    client.post(partner_url(f"/deliveries/{assigned['id']}/pickup"), headers=csrf(client))
    back = client.post(partner_url(f"/deliveries/{assigned['id']}/release"), json={}, headers=csrf(client))
    assert back.status_code == 409


def test_capacity_limits_how_many_deliveries_a_partner_holds(
    client: TestClient, catalog: tuple[str, str], env: Callable[..., None]  # noqa: F811
) -> None:
    env(delivery_max_active_per_partner="1")
    first_shop, first_order = place_and_prepare_order(client, catalog, request_id="delivery-cap-1")
    onboard(client, PARTNER_NEAR, NEAR)
    mark_ready(client, first_shop, first_order)
    sign_in(client, PARTNER_NEAR)
    (offer,) = offers(client)
    client.post(partner_url(f"/offers/{offer['id']}/accept"), headers=csrf(client))

    # A second ready order is not offered to the partner who is already at capacity.
    sign_in(client, CUSTOMER)
    add_to_cart(client, first_shop.item("Butter Chicken"), quantity=1)
    address = create_address(client, line1="45 Residency Road")
    second_order = place(client, address, request_id="delivery-cap-2").json()["order"]["id"]
    sign_in(client, OWNER)
    advance(client, first_shop.restaurant_id, second_order, "confirmed")
    advance(client, first_shop.restaurant_id, second_order, "preparing")
    advance(client, first_shop.restaurant_id, second_order, "ready_for_pickup")
    assert delivery_status(second_order) == "searching"
    sign_in(client, PARTNER_NEAR)
    assert offers(client) == []



