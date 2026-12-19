"""Shared setup for cart, checkout and address tests. Builds real restaurants and menus through the public APIs."""

from dataclasses import dataclass

from fastapi.testclient import TestClient

from tests.test_discovery import publish, slug_for
from tests.test_restaurants import csrf, sign_in, signup

OWNER = "chef@example.com"
CUSTOMER = "guest@example.com"
ADMIN = "ops@example.com"

DISHES = (("Butter Chicken", "non_veg", "320"), ("Paneer Tikka", "veg", "249"))

ADDRESS = {
    "label": "Home",
    "recipient_name": "Asha Rao",
    "phone": "9876543210",
    "line1": "12 MG Road",
    "city": "Mumbai",
    "state": "Maharashtra",
    "postal_code": "400001",
}


@dataclass(frozen=True)
class Shop:
    restaurant_id: str
    slug: str
    items: dict[str, str]  # dish name -> menu item id

    def item(self, name: str) -> str:
        return self.items[name]


def build_shop(
    client: TestClient,
    catalog: tuple[str, str],
    *,
    name: str = "Spice Route",
    owner: str = OWNER,
    open_monday: bool = True,
) -> Shop:
    """Leaves the owner signed in. Callers sign in as the customer afterwards."""
    category_id, cuisine_id = catalog
    restaurant_id = publish(
        client,
        owner=owner,
        name=name,
        category_id=category_id,
        cuisine_id=cuisine_id,
        dishes=DISHES,
        open_monday=open_monday,
    )
    menu = client.get(f"/api/restaurants/{restaurant_id}/menu").json()
    items = {item["name"]: item["id"] for category in menu["categories"] for item in category["items"]}
    return Shop(restaurant_id=restaurant_id, slug=slug_for(client, name), items=items)


def add_variant(client: TestClient, shop: Shop, dish: str, name: str, price_delta: str) -> str:
    response = client.post(
        f"/api/restaurants/{shop.restaurant_id}/menu/items/{shop.item(dish)}/variants",
        json={"name": name, "price_delta": price_delta},
        headers=csrf(client),
    )
    assert response.status_code == 201, response.text
    return next(v["id"] for v in response.json()["variants"] if v["name"] == name)


def add_addon_group(
    client: TestClient,
    shop: Shop,
    dish: str,
    *,
    name: str,
    min_select: int,
    max_select: int,
    addons: list[tuple[str, str]],
) -> dict[str, str]:
    """Creates a group and its add-ons. Returns add-on name -> id."""
    item_id = shop.item(dish)
    base = f"/api/restaurants/{shop.restaurant_id}/menu/items/{item_id}"
    group = client.post(
        f"{base}/addon-groups",
        json={"name": name, "min_select": min_select, "max_select": max_select},
        headers=csrf(client),
    )
    assert group.status_code == 201, group.text
    group_id = next(g["id"] for g in group.json()["addon_groups"] if g["name"] == name)
    ids: dict[str, str] = {}
    for addon_name, price in addons:
        response = client.post(
            f"{base}/addon-groups/{group_id}/addons",
            json={"name": addon_name, "price": price},
            headers=csrf(client),
        )
        assert response.status_code == 201, response.text
        ids[addon_name] = next(
            a["id"]
            for g in response.json()["addon_groups"]
            if g["id"] == group_id
            for a in g["addons"]
            if a["name"] == addon_name
        )
    return ids


def set_item_flag(client: TestClient, shop: Shop, dish: str, *, is_available: bool) -> None:
    response = client.patch(
        f"/api/restaurants/{shop.restaurant_id}/menu/items/{shop.item(dish)}",
        json={"is_available": is_available},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.text


def set_min_order(client: TestClient, shop: Shop, amount: str) -> None:
    response = client.patch(
        f"/api/restaurants/{shop.restaurant_id}",
        json={"min_order_amount": amount},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.text


def suspend(client: TestClient, restaurant_id: str) -> None:
    sign_in(client, ADMIN)
    response = client.post(
        f"/api/admin/restaurants/{restaurant_id}/suspend",
        json={"reason": "Investigating a complaint"},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.text


def sign_up_customer(client: TestClient) -> None:
    """Registers and signs in the test customer. Leaves them signed in."""
    signup(client, CUSTOMER)


def add_to_cart(client: TestClient, item_id: str, **extra: object) -> object:
    body = {"menu_item_id": item_id, **extra}
    return client.post("/api/cart/items", json=body, headers=csrf(client))


def create_address(client: TestClient, **overrides: str) -> str:
    response = client.post("/api/addresses", json={**ADDRESS, **overrides}, headers=csrf(client))
    assert response.status_code == 201, response.text
    return response.json()["id"]
