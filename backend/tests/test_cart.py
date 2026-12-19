from fastapi.testclient import TestClient

from tests.commerce_helpers import (
    CUSTOMER,
    add_addon_group,
    add_to_cart,
    add_variant,
    build_shop,
    set_item_flag,
    set_min_order,
    sign_up_customer,
    suspend,
)
from tests.helpers import requires_database
from tests.test_discovery import catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_restaurants import csrf, sign_in, signup

pytestmark = requires_database


def issue_codes(body: dict) -> list[str]:
    return [issue["code"] for issue in body["issues"]]


def line_issue_codes(line: dict) -> list[str]:
    return [issue["code"] for issue in line["issues"]]


def test_empty_cart_has_no_restaurant_and_cannot_checkout(client: TestClient, pinned_clock: None) -> None:
    sign_up_customer(client)
    body = client.get("/api/cart").json()
    assert body == {
        "restaurant": None,
        "lines": [],
        "item_count": 0,
        "subtotal": "0.00",
        "issues": [],
        "can_checkout": False,
    }


def test_cart_requires_sign_in(client: TestClient, pinned_clock: None) -> None:
    assert client.get("/api/cart").status_code == 401


def test_adding_a_dish_prices_it_on_the_server(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    response = add_to_cart(client, shop.item("Butter Chicken"), quantity=2)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["restaurant"]["name"] == "Spice Route"
    assert body["lines"][0]["unit_price"] == "320.00"
    assert body["lines"][0]["line_total"] == "640.00"
    assert body["subtotal"] == "640.00"
    assert body["item_count"] == 2
    assert body["can_checkout"] is True


def test_adding_the_same_configuration_merges_quantity(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Paneer Tikka"))
    body = add_to_cart(client, shop.item("Paneer Tikka"), quantity=3).json()
    assert len(body["lines"]) == 1
    assert body["lines"][0]["quantity"] == 4


def test_quantity_limit_per_line(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    assert add_to_cart(client, shop.item("Paneer Tikka"), quantity=20).status_code == 201
    response = add_to_cart(client, shop.item("Paneer Tikka"), quantity=1)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "quantity_limit"
    assert add_to_cart(client, shop.item("Paneer Tikka"), quantity=0).status_code == 422


def test_size_is_required_when_the_dish_has_sizes(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    large = add_variant(client, shop, "Butter Chicken", "Large", "80")
    sign_up_customer(client)

    missing = add_to_cart(client, shop.item("Butter Chicken"))
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "invalid_options"

    body = add_to_cart(client, shop.item("Butter Chicken"), variant_id=large).json()
    assert body["lines"][0]["variant"]["name"] == "Large"
    assert body["lines"][0]["unit_price"] == "400.00"


def test_add_on_group_rules_are_enforced(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    ids = add_addon_group(
        client,
        shop,
        "Paneer Tikka",
        name="Dips",
        min_select=1,
        max_select=2,
        addons=[("Mint chutney", "30"), ("Hung curd", "20"), ("Pickle", "10")],
    )
    sign_up_customer(client)

    too_few = add_to_cart(client, shop.item("Paneer Tikka"), addon_ids=[])
    assert too_few.status_code == 422
    assert "at least 1" in too_few.json()["error"]["message"]

    too_many = add_to_cart(
        client,
        shop.item("Paneer Tikka"),
        addon_ids=[ids["Mint chutney"], ids["Hung curd"], ids["Pickle"]],
    )
    assert too_many.status_code == 422

    duplicate = add_to_cart(client, shop.item("Paneer Tikka"), addon_ids=[ids["Pickle"], ids["Pickle"]])
    assert duplicate.status_code == 422

    body = add_to_cart(client, shop.item("Paneer Tikka"), addon_ids=[ids["Mint chutney"]]).json()
    assert body["lines"][0]["unit_price"] == "279.00"
    assert [addon["name"] for addon in body["lines"][0]["addons"]] == ["Mint chutney"]


def test_an_add_on_from_another_dish_is_rejected(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    ids = add_addon_group(client, shop, "Butter Chicken", name="Sides", min_select=0, max_select=1, addons=[("Naan", "30")])
    sign_up_customer(client)
    response = add_to_cart(client, shop.item("Paneer Tikka"), addon_ids=[ids["Naan"]])
    assert response.status_code == 422


def test_unknown_dish_is_not_found(client: TestClient, catalog: tuple[str, str]) -> None:
    build_shop(client, catalog)
    sign_up_customer(client)
    response = add_to_cart(client, "00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_switched_off_dish_cannot_be_added(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    set_item_flag(client, shop, "Paneer Tikka", is_available=False)
    sign_up_customer(client)
    response = add_to_cart(client, shop.item("Paneer Tikka"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "item_unavailable"


def test_second_restaurant_needs_an_empty_cart(client: TestClient, catalog: tuple[str, str]) -> None:
    first = build_shop(client, catalog, name="Spice Route", owner="chef1@example.com")
    second = build_shop(client, catalog, name="Harbour Grill", owner="chef2@example.com")
    sign_up_customer(client)

    assert add_to_cart(client, first.item("Paneer Tikka")).status_code == 201
    conflict = add_to_cart(client, second.item("Butter Chicken"))
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "cart_restaurant_conflict"
    assert conflict.json()["error"]["details"] == {"current_restaurant": "Spice Route"}

    assert client.delete("/api/cart", headers=csrf(client)).status_code == 204
    body = add_to_cart(client, second.item("Butter Chicken")).json()
    assert body["restaurant"]["name"] == "Harbour Grill"
    assert body["item_count"] == 1


def test_quantity_can_be_changed_and_lines_removed(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    body = add_to_cart(client, shop.item("Butter Chicken")).json()
    line_id = body["lines"][0]["id"]

    changed = client.patch(f"/api/cart/items/{line_id}", json={"quantity": 3}, headers=csrf(client))
    assert changed.status_code == 200, changed.text
    assert changed.json()["subtotal"] == "960.00"

    too_many = client.patch(f"/api/cart/items/{line_id}", json={"quantity": 21}, headers=csrf(client))
    assert too_many.status_code == 422

    removed = client.delete(f"/api/cart/items/{line_id}", headers=csrf(client))
    assert removed.status_code == 200
    assert removed.json()["lines"] == []


def test_a_customer_cannot_touch_another_customers_line(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    line_id = add_to_cart(client, shop.item("Butter Chicken")).json()["lines"][0]["id"]

    signup(client, "stranger@example.com")
    assert client.patch(f"/api/cart/items/{line_id}", json={"quantity": 2}, headers=csrf(client)).status_code == 404
    assert client.delete(f"/api/cart/items/{line_id}", headers=csrf(client)).status_code == 404
    assert client.get("/api/cart").json()["lines"] == []


def test_switched_off_dish_stays_in_the_cart_with_a_problem(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Butter Chicken"))

    sign_in(client, "chef@example.com")
    set_item_flag(client, shop, "Butter Chicken", is_available=False)
    sign_in(client, CUSTOMER)

    body = client.get("/api/cart").json()
    assert line_issue_codes(body["lines"][0]) == ["item_unavailable"]
    assert body["can_checkout"] is False


def test_closed_restaurant_blocks_checkout(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog, open_monday=False)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Paneer Tikka"))
    body = client.get("/api/cart").json()
    assert "restaurant_closed" in issue_codes(body)
    assert body["can_checkout"] is False


def test_minimum_order_blocks_checkout_until_reached(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    set_min_order(client, shop, "300")
    sign_up_customer(client)
    body = add_to_cart(client, shop.item("Paneer Tikka")).json()
    assert body["subtotal"] == "249.00"
    assert issue_codes(body) == ["below_minimum"]
    assert body["can_checkout"] is False

    body = add_to_cart(client, shop.item("Paneer Tikka")).json()
    assert issue_codes(body) == []
    assert body["can_checkout"] is True


def test_suspended_restaurant_blocks_its_cart(client: TestClient, catalog: tuple[str, str]) -> None:
    shop = build_shop(client, catalog)
    sign_up_customer(client)
    add_to_cart(client, shop.item("Paneer Tikka"))

    suspend(client, shop.restaurant_id)
    sign_in(client, CUSTOMER)  # the admin login replaced the customer's cookies
    body = client.get("/api/cart").json()
    assert issue_codes(body) == ["restaurant_unavailable"]
    assert body["can_checkout"] is False

    # Adding is refused outright: the restaurant is no longer publicly visible.
    assert add_to_cart(client, shop.item("Paneer Tikka")).status_code == 404
