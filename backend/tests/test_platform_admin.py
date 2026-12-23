"""Super admin: dashboard, user suspension, coupons, commissions, monitoring, audit log and partner reinstatement."""

from decimal import Decimal

from fastapi.testclient import TestClient

from tests.commerce_helpers import CUSTOMER, build_shop, sign_up_customer
from tests.helpers import TEST_PASSWORD, create_super_admin, requires_database
from tests.test_delivery import apply_as_partner, approve, ensure_admin, place_and_prepare_order
from tests.test_discovery import catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_orders import clock, env, place  # noqa: F401  (fixtures)
from tests.test_restaurants import csrf, sign_in

pytestmark = requires_database

PLATFORM_ADMIN = "platform-ops@example.com"
OTHER_ADMIN = "second-admin@example.com"


def admin_session(client: TestClient) -> None:
    create_super_admin(PLATFORM_ADMIN)
    sign_in(client, PLATFORM_ADMIN)


def user_id_for(client: TestClient, email: str) -> str:
    items = client.get("/api/admin/users", params={"q": email}).json()["items"]
    assert len(items) == 1, items
    return items[0]["id"]


def test_admin_routes_refuse_anonymous_and_customers(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    assert client.get("/api/admin/dashboard").status_code == 401
    sign_up_customer(client)
    for path in ("/api/admin/dashboard", "/api/admin/users", "/api/admin/coupons", "/api/admin/orders", "/api/admin/audit-logs"):
        assert client.get(path).status_code == 403, path


def test_dashboard_reports_live_work(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    place_and_prepare_order(client, catalog)
    admin_session(client)
    body = client.get("/api/admin/dashboard", params={"days": 7}).json()
    assert body["days"] == 7
    assert len(body["daily"]) == 7
    assert body["approved_restaurants"] >= 1
    assert body["open_orders"] >= 1
    assert body["customers"] >= 1


def test_dashboard_rejects_windows_outside_the_limit(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    admin_session(client)
    assert client.get("/api/admin/dashboard", params={"days": 0}).status_code == 422
    assert client.get("/api/admin/dashboard", params={"days": 91}).status_code == 422


def test_default_commission_and_restaurant_override(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    shop = build_shop(client, catalog)
    admin_session(client)

    assert Decimal(client.get("/api/admin/settings").json()["default_commission_percent"]) == 0
    response = client.put("/api/admin/settings", json={"default_commission_percent": "10"}, headers=csrf(client))
    assert response.status_code == 200, response.text

    response = client.put(
        f"/api/admin/restaurants/{shop.restaurant_id}/commission", json={"percent": "25"}, headers=csrf(client)
    )
    assert response.status_code == 204, response.text
    rows = client.get("/api/admin/commissions").json()["items"]
    row = next(r for r in rows if r["restaurant_id"] == shop.restaurant_id)
    assert Decimal(row["percent"]) == 25
    assert Decimal(row["effective_percent"]) == 25

    # Clearing the override hands the restaurant back to the platform default.
    response = client.put(
        f"/api/admin/restaurants/{shop.restaurant_id}/commission", json={"percent": None}, headers=csrf(client)
    )
    assert response.status_code == 204, response.text
    row = next(r for r in client.get("/api/admin/commissions").json()["items"] if r["restaurant_id"] == shop.restaurant_id)
    assert row["percent"] is None
    assert Decimal(row["effective_percent"]) == 10


def test_commission_rates_are_bounded(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    admin_session(client)
    response = client.put("/api/admin/settings", json={"default_commission_percent": "101"}, headers=csrf(client))
    assert response.status_code == 422


def test_suspension_ends_access_and_reactivation_restores_it(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    sign_up_customer(client)
    customer_session = dict(client.cookies)
    admin_session(client)
    customer_id = user_id_for(client, CUSTOMER)

    response = client.post(f"/api/admin/users/{customer_id}/suspend", json={"reason": "Chargeback abuse"}, headers=csrf(client))
    assert response.status_code == 200, response.text
    assert response.json()["is_active"] is False

    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": CUSTOMER, "password": TEST_PASSWORD}).status_code != 200

    # The earlier session cookies no longer grant access.
    client.cookies.update(customer_session)  # restore the stolen-looking session
    assert client.get("/api/users/me").status_code in (401, 403)

    sign_in(client, PLATFORM_ADMIN)
    response = client.post(f"/api/admin/users/{customer_id}/reactivate", headers=csrf(client))
    assert response.status_code == 200, response.text
    assert response.json()["is_active"] is True
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": CUSTOMER, "password": TEST_PASSWORD}).status_code == 200


def test_admins_cannot_suspend_themselves_or_other_admins(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    create_super_admin(OTHER_ADMIN)
    admin_session(client)
    own_id = user_id_for(client, PLATFORM_ADMIN)
    other_id = user_id_for(client, OTHER_ADMIN)

    response = client.post(f"/api/admin/users/{own_id}/suspend", json={"reason": "Oops"}, headers=csrf(client))
    assert response.status_code == 409
    assert "cannot_suspend_self" in response.text

    response = client.post(f"/api/admin/users/{other_id}/suspend", json={"reason": "Oops"}, headers=csrf(client))
    assert response.status_code == 409
    assert "cannot_suspend_admin" in response.text


def test_coupons_can_be_created_paused_and_not_duplicated(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    admin_session(client)
    body = {"code": "welcome50", "discount_type": "flat", "value": "50", "min_order_amount": "200"}
    response = client.post("/api/admin/coupons", json=body, headers=csrf(client))
    assert response.status_code == 201, response.text
    coupon = response.json()
    assert coupon["code"] == "WELCOME50"
    assert coupon["is_active"] is True

    response = client.post("/api/admin/coupons", json=body, headers=csrf(client))
    assert response.status_code == 409
    assert "coupon_code_taken" in response.text

    response = client.patch(f"/api/admin/coupons/{coupon['id']}", json={"is_active": False}, headers=csrf(client))
    assert response.status_code == 200, response.text
    assert response.json()["is_active"] is False

    response = client.post(
        "/api/admin/coupons",
        json={"code": "BADPERCENT", "discount_type": "percent", "value": "150"},
        headers=csrf(client),
    )
    assert response.status_code == 422


def test_monitors_list_orders_and_payments(client: TestClient, catalog: tuple[str, str]) -> None:  # noqa: F811
    _, order_id = place_and_prepare_order(client, catalog)
    admin_session(client)
    orders = client.get("/api/admin/orders", params={"status": "preparing"}).json()
    assert any(order["id"] == order_id for order in orders)
    assert client.get("/api/admin/payments").status_code == 200
    assert client.get("/api/admin/refunds").status_code == 200


def test_audit_log_records_platform_changes(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    admin_session(client)
    client.put("/api/admin/settings", json={"default_commission_percent": "12"}, headers=csrf(client))
    client.post(
        "/api/admin/coupons",
        json={"code": "AUDITED", "discount_type": "flat", "value": "10"},
        headers=csrf(client),
    )
    entries = client.get("/api/admin/audit-logs", params={"entity_type": "coupon"}).json()["items"]
    assert any(entry["action"] == "coupon.create" and entry["actor_email"] == PLATFORM_ADMIN for entry in entries)
    all_entries = client.get("/api/admin/audit-logs").json()["items"]
    assert any(entry["action"] == "settings.default_commission" for entry in all_entries)


def test_suspended_delivery_partner_can_be_reinstated(client: TestClient, pinned_clock: None) -> None:  # noqa: F811
    partner_id = apply_as_partner(client, "rider-reinstate@example.com")
    approve(client, partner_id)
    ensure_admin()
    sign_in(client, "delivery-ops@example.com")
    response = client.post(f"/api/admin/delivery-partners/{partner_id}/suspend", json={"reason": "Missed pickups"}, headers=csrf(client))
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "suspended"

    response = client.post(f"/api/admin/delivery-partners/{partner_id}/reinstate", headers=csrf(client))
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"

