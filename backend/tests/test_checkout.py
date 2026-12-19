from fastapi.testclient import TestClient

from tests.commerce_helpers import (
    CUSTOMER,
    add_to_cart,
    build_shop,
    create_address,
    set_min_order,
    sign_up_customer,
    suspend,
)
from tests.helpers import insert_coupon, requires_database
from tests.test_discovery import catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_restaurants import csrf, sign_in, signup

pytestmark = requires_database

QUOTE = "/api/checkout/quote"


def quote(client: TestClient, address_id: str, coupon: str | None = None) -> object:
    body: dict[str, object] = {"address_id": address_id}
    if coupon is not None:
        body["coupon_code"] = coupon
    return client.post(QUOTE, json=body, headers=csrf(client))


def issue_codes(body: dict) -> list[str]:
    return [issue["code"] for issue in body["issues"]]


def test_quote_needs_sign_in_and_an_owned_address(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    address = create_address(client)

    client.cookies.clear()
    assert client.post(QUOTE, json={"address_id": address}).status_code == 401

    signup(client, "other@example.com")  # a different customer
    add_to_cart(client, shop.item("Butter Chicken"))
    response = quote(client, address)
    assert response.status_code == 404


def test_empty_cart_cannot_be_quoted(client: TestClient, pinned_clock: None) -> None:
    sign_up_customer(client)
    address = create_address(client)
    response = quote(client, address)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "cart_empty"


def test_quote_prices_food_tax_and_delivery(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    address = create_address(client)

    body = quote(client, address).json()
    assert body["totals"] == {
        "subtotal": "320.00",
        "discount": "0.00",
        "taxable_amount": "320.00",
        "tax_percent": "5.00",
        "tax": "16.00",
        "delivery_fee": "40.00",
        "total": "376.00",
        "currency": "INR",
    }
    assert body["can_place_order"] is True
    assert body["issues"] == []
    assert body["address"]["city"] == "Mumbai"
    assert body["coupon"] is None


def test_delivery_is_free_above_the_threshold(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    address = create_address(client)

    totals = quote(client, address).json()["totals"]
    assert totals["subtotal"] == "640.00"
    assert totals["delivery_fee"] == "0.00"
    assert totals["total"] == "672.00"


def test_flat_coupon_reduces_the_taxable_amount(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    insert_coupon("SAVE50", discount_type="flat", value="50")
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    address = create_address(client)

    body = quote(client, address, coupon="save50").json()  # codes are case-insensitive
    assert body["coupon"]["code"] == "SAVE50"
    assert body["totals"]["discount"] == "50.00"
    assert body["totals"]["taxable_amount"] == "270.00"
    assert body["totals"]["tax"] == "13.50"
    assert body["totals"]["total"] == "323.50"


def test_percentage_coupon_respects_its_cap(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    insert_coupon("TWENTY", discount_type="percent", value="20", max_discount="40")
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    address = create_address(client)

    totals = quote(client, address, coupon="TWENTY").json()["totals"]
    assert totals["discount"] == "40.00"


def test_invalid_coupons_explain_why(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    other = build_shop(client, catalog, name="Harbour Grill", owner="chef2@example.com")
    insert_coupon("EXPIRED", ends_at="2020-01-01T00:00:00+00:00")
    insert_coupon("OFFLINE", is_active=False)
    insert_coupon("BIGSPEND", min_order_amount="1000")
    insert_coupon("ELSEWHERE", restaurant_id=other.restaurant_id)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    address = create_address(client)

    expected = {
        "NOSUCH": "not_found",
        "OFFLINE": "not_found",
        "EXPIRED": "expired",
        "BIGSPEND": "below_minimum",
        "ELSEWHERE": "wrong_restaurant",
    }
    for code, reason in expected.items():
        response = quote(client, address, coupon=code)
        assert response.status_code == 422, code
        assert response.json()["error"]["code"] == "coupon_invalid"
        assert response.json()["error"]["details"] == {"reason": reason}


def test_closed_restaurant_is_reported_as_a_blocking_issue(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog, open_monday=False)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Paneer Tikka"))
    address = create_address(client)

    body = quote(client, address).json()
    assert body["can_place_order"] is False
    assert "restaurant_closed" in issue_codes(body)


def test_below_minimum_order_is_reported(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    set_min_order(client, shop, "400")
    sign_up_customer(client)
    add_to_cart(client, shop.item("Paneer Tikka"))
    address = create_address(client)

    body = quote(client, address).json()
    assert issue_codes(body) == ["below_minimum"]
    assert body["can_place_order"] is False


def test_suspended_restaurant_cannot_be_checked_out(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Paneer Tikka"))
    address = create_address(client)

    suspend(client, shop.restaurant_id)
    sign_in(client, CUSTOMER)
    response = quote(client, address)
    assert response.status_code == 200
    assert "restaurant_unavailable" in issue_codes(response.json())
    assert response.json()["can_place_order"] is False


def test_quote_is_not_saved(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))
    address = create_address(client)
    quote(client, address, coupon="SAVE50")
    # Pricing is a read: the cart is unchanged and no order exists yet.
    assert client.get("/api/cart").json()["subtotal"] == "320.00"
