"""Restaurant dashboard: preparation delays and the summary figures. Real HTTP calls, no payment gateway needed."""

from fastapi.testclient import TestClient

from tests.commerce_helpers import CUSTOMER, OWNER, add_to_cart, build_shop, create_address
from tests.helpers import requires_database
from tests.test_discovery import catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_orders import order_detail, place, start
from tests.test_restaurants import csrf, sign_in, signup

pytestmark = requires_database


def restaurant_url(shop_id: str, suffix: str = "") -> str:
    return f"/api/restaurants/{shop_id}/orders{suffix}"


def accept(client: TestClient, shop_id: str, order_id: str, to_status: str = "confirmed", reason: str | None = None) -> dict:  # type: ignore[type-arg]
    body: dict[str, str] = {"to_status": to_status}
    if reason:
        body["reason"] = reason
    response = client.post(restaurant_url(shop_id, f"/{order_id}/status"), json=body, headers=csrf(client))
    assert response.status_code == 200, response.text
    return response.json()


def test_delays_need_an_accepted_order_and_stack_up_to_a_limit(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    order_id = place(client, address).json()["order"]["id"]

    sign_in(client, OWNER)
    too_early = client.post(restaurant_url(shop.restaurant_id, f"/{order_id}/delay"), json={"minutes": 10}, headers=csrf(client))
    assert too_early.status_code == 409
    assert too_early.json()["error"]["code"] == "invalid_transition"

    accept(client, shop.restaurant_id, order_id)
    first = client.post(restaurant_url(shop.restaurant_id, f"/{order_id}/delay"), json={"minutes": 10}, headers=csrf(client))
    assert first.status_code == 200, first.text
    assert first.json()["prep_delay_minutes"] == 10
    second = client.post(restaurant_url(shop.restaurant_id, f"/{order_id}/delay"), json={"minutes": 15}, headers=csrf(client))
    assert second.json()["prep_delay_minutes"] == 25
    assert [event["note"] for event in second.json()["history"]][-1] == "Preparation delayed by 15 minutes."

    # One request adds at most 60 minutes; the total is capped at 120 across requests (25 + 60 + 60 > 120).
    big = client.post(restaurant_url(shop.restaurant_id, f"/{order_id}/delay"), json={"minutes": 60}, headers=csrf(client))
    assert big.json()["prep_delay_minutes"] == 85
    too_big = client.post(restaurant_url(shop.restaurant_id, f"/{order_id}/delay"), json={"minutes": 60}, headers=csrf(client))
    assert too_big.status_code == 409
    assert too_big.json()["error"]["code"] == "delay_limit"

    too_small = client.post(restaurant_url(shop.restaurant_id, f"/{order_id}/delay"), json={"minutes": 2}, headers=csrf(client))
    assert too_small.status_code == 422

    sign_in(client, CUSTOMER)
    assert order_detail(client, order_id)["prep_delay_minutes"] == 85


def test_dashboard_counts_only_accepted_and_active_orders_as_revenue(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    accepted = place(client, address, request_id="dash-accepted").json()["order"]["id"]
    sign_in(client, OWNER)
    accept(client, shop.restaurant_id, accepted)
    sign_in(client, CUSTOMER)

    signup(client, "other-diner@example.com")
    add_to_cart(client, shop.item("Paneer Tikka"), quantity=1)
    other_address = create_address(client)
    rejected = place(client, other_address, request_id="dash-rejected").json()["order"]["id"]
    sign_in(client, OWNER)
    accept(client, shop.restaurant_id, rejected, to_status="rejected", reason="Out of paneer")

    summary = client.get(restaurant_url(shop.restaurant_id, "/summary"), params={"days": 1})
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["days"] == 1
    assert body["orders"] == 2
    assert body["open_orders"] == 1
    assert body["by_status"] == {"confirmed": 1, "rejected": 1}
    assert body["revenue"] == "672.00"  # the rejected order is not revenue
    assert body["top_items"] == [{"name": "Butter Chicken", "quantity": 2, "revenue": "640.00"}]
    assert body["average_acceptance_minutes"] is not None
    assert len(body["daily"]) == 1


def test_dashboard_is_limited_to_restaurant_members(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, _ = start(client, catalog)

    signup(client, "stranger-owner@example.com")
    assert client.get(restaurant_url(shop.restaurant_id, "/summary")).status_code == 404

    # Customers are not members, so they get the same 404 as any other outsider.
    sign_in(client, CUSTOMER)
    assert client.get(restaurant_url(shop.restaurant_id, "/summary")).status_code == 404


def test_daily_breakdown_has_one_point_per_day_in_the_window(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop = build_shop(client, catalog)
    sign_in(client, OWNER)
    body = client.get(restaurant_url(shop.restaurant_id, "/summary"), params={"days": 7}).json()
    assert len(body["daily"]) == 7
    assert body["orders"] == 0
    assert body["average_acceptance_minutes"] is None
    assert body["top_items"] == []
    assert body["from_date"] <= body["to_date"]
