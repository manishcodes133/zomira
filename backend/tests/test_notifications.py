"""Notifications: what each party is told, reading them, and the live feed over WebSocket.

Real HTTP and WebSocket calls against the test database.
"""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.cookies import ACCESS_COOKIE
from app.core.config import get_settings
from tests.commerce_helpers import CUSTOMER, OWNER, add_to_cart, build_shop, create_address, sign_up_customer
from tests.helpers import requires_database
from tests.test_discovery import catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_orders import clock, order_detail, place, start  # noqa: F401  (fixtures)
from tests.test_restaurants import csrf, sign_in, signup

pytestmark = requires_database

OTHER = "someone-else@example.com"
NOTIFICATIONS = "/api/notifications"


def restaurant_url(shop_id: str, suffix: str = "") -> str:
    return f"/api/restaurants/{shop_id}/orders{suffix}"


def set_status(client: TestClient, shop_id: str, order_id: str, to_status: str) -> None:
    response = client.post(restaurant_url(shop_id, f"/{order_id}/status"), json={"to_status": to_status}, headers=csrf(client))
    assert response.status_code == 200, response.text


def socket_headers(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(ACCESS_COOKIE)
    assert token, "sign in first"
    return {"cookie": f"{ACCESS_COOKIE}={token}", "origin": get_settings().cors_origins[0]}


def next_event(socket, wanted: str) -> dict:  # type: ignore[type-arg]
    """Reads events until one of the wanted type arrives. Other events (pings, subscriptions) are skipped."""
    while True:
        event = socket.receive_json()
        if event["type"] == wanted:
            return event


def test_customer_and_restaurant_are_told_about_a_new_order(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    order_id = place(client, address, request_id="notify-placed").json()["order"]["id"]

    sign_in(client, CUSTOMER)
    listing = client.get(NOTIFICATIONS).json()
    assert listing["unread_count"] == 1
    assert listing["items"][0]["kind"] == "order.placed"
    assert order_id in listing["items"][0]["data"]["order_id"]

    sign_in(client, OWNER)
    owner_listing = client.get(NOTIFICATIONS).json()
    assert [item["kind"] for item in owner_listing["items"]] == ["restaurant.order_placed"]
    assert owner_listing["items"][0]["title"] == "New order"


def test_each_status_change_tells_the_customer_once(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    order_id = place(client, address, request_id="notify-steps").json()["order"]["id"]
    sign_in(client, OWNER)
    set_status(client, shop.restaurant_id, order_id, "confirmed")
    set_status(client, shop.restaurant_id, order_id, "preparing")

    sign_in(client, CUSTOMER)
    kinds = [item["kind"] for item in client.get(NOTIFICATIONS, params={"limit": 50}).json()["items"]]
    assert kinds == ["order.preparing", "order.confirmed", "order.placed"]


def test_reading_notifications_is_private_and_idempotent(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    place(client, address, request_id="notify-read")
    sign_in(client, CUSTOMER)
    first = client.get(NOTIFICATIONS).json()["items"][0]

    signup(client, OTHER)
    assert client.post(f"{NOTIFICATIONS}/{first['id']}/read", headers=csrf(client)).status_code == 404

    sign_in(client, CUSTOMER)
    read = client.post(f"{NOTIFICATIONS}/{first['id']}/read", headers=csrf(client))
    assert read.status_code == 200 and read.json()["read_at"] is not None
    again = client.post(f"{NOTIFICATIONS}/{first['id']}/read", headers=csrf(client))
    assert datetime.fromisoformat(again.json()["read_at"]) == datetime.fromisoformat(read.json()["read_at"])  # same instant
    assert client.get(NOTIFICATIONS).json()["unread_count"] == 0


def test_read_all_clears_the_unread_count(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    order_id = place(client, address, request_id="notify-all").json()["order"]["id"]
    sign_in(client, OWNER)
    set_status(client, shop.restaurant_id, order_id, "confirmed")
    sign_in(client, CUSTOMER)
    assert client.get(NOTIFICATIONS).json()["unread_count"] == 2
    cleared = client.post(f"{NOTIFICATIONS}/read-all", headers=csrf(client)).json()
    assert cleared["updated"] == 2
    assert client.get(NOTIFICATIONS).json()["unread_count"] == 0


def test_the_live_feed_refuses_sockets_without_a_session_or_from_another_site(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws", headers={"origin": get_settings().cors_origins[0]}):
            pass

    sign_up_customer(client)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws", headers={**socket_headers(client), "origin": "https://evil.example"}):
            pass


def test_customers_follow_their_order_and_nobody_else_can(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    order_id = place(client, address, request_id="ws-order").json()["order"]["id"]
    customer_headers = socket_headers(client)

    with client.websocket_connect("/api/ws", headers=customer_headers) as socket:
        assert socket.receive_json()["type"] == "connected"
        socket.send_json({"action": "subscribe", "topic": f"order:{order_id}"})
        assert next_event(socket, "subscribed")["topic"] == f"order:{order_id}"

        sign_in(client, OWNER)
        set_status(client, shop.restaurant_id, order_id, "confirmed")
        event = next_event(socket, "order.status")
        assert event["topic"] == f"order:{order_id}"
        assert event["data"] == {"order_id": order_id, "status": "confirmed"}

    signup(client, OTHER)
    stranger_headers = socket_headers(client)
    with client.websocket_connect("/api/ws", headers=stranger_headers) as socket:
        socket.receive_json()
        socket.send_json({"action": "subscribe", "topic": f"order:{order_id}"})
        error = next_event(socket, "error")
        assert error["data"]["code"] == "forbidden"

        socket.send_json({"action": "subscribe", "topic": f"restaurant:{shop.restaurant_id}"})
        assert next_event(socket, "error")["data"]["code"] == "forbidden"


def test_restaurant_staff_follow_the_restaurant_and_customers_do_not(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    order_id = place(client, address, request_id="ws-restaurant").json()["order"]["id"]
    sign_in(client, OWNER)
    owner_headers = socket_headers(client)

    with client.websocket_connect("/api/ws", headers=owner_headers) as socket:
        socket.receive_json()
        socket.send_json({"action": "subscribe", "topic": f"restaurant:{shop.restaurant_id}"})
        assert next_event(socket, "subscribed")["topic"] == f"restaurant:{shop.restaurant_id}"
        set_status(client, shop.restaurant_id, order_id, "confirmed")
        event = next_event(socket, "order.status")
        assert event["topic"] == f"restaurant:{shop.restaurant_id}"
        assert event["data"]["order_number"].startswith("ZM")

    sign_in(client, CUSTOMER)
    with client.websocket_connect("/api/ws", headers=socket_headers(client)) as socket:
        socket.receive_json()
        socket.send_json({"action": "subscribe", "topic": f"restaurant:{shop.restaurant_id}"})
        assert next_event(socket, "error")["data"]["code"] == "forbidden"


def test_the_personal_feed_receives_notifications_without_subscribing(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop, address = start(client, catalog)
    customer_headers = socket_headers(client)
    with client.websocket_connect("/api/ws", headers=customer_headers) as socket:
        socket.receive_json()
        place(client, address, request_id="ws-personal")
        sign_in(client, CUSTOMER)  # the socket keeps its own session; this only changes the client's cookies
        event = next_event(socket, "notification")
        assert event["topic"] == "user"
        assert event["data"]["kind"] == "order.placed"


def test_an_unsubscribed_or_invalid_request_gets_a_clear_answer(client: TestClient) -> None:
    sign_up_customer(client)
    with client.websocket_connect("/api/ws", headers=socket_headers(client)) as socket:
        socket.receive_json()
        socket.send_text("not json")
        assert next_event(socket, "error")["data"]["code"] == "invalid_json"
        socket.send_json({"action": "subscribe", "topic": "user:00000000-0000-0000-0000-000000000000"})
        assert next_event(socket, "error")["data"]["code"] == "forbidden"
        socket.send_json({"action": "unsubscribe", "topic": "user"})
        assert next_event(socket, "error")["data"]["code"] == "forbidden"
        socket.send_json({"action": "ping"})
        assert next_event(socket, "pong")["type"] == "pong"
