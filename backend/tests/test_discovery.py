from collections.abc import Iterator
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.shared.clock import RESTAURANT_TIMEZONE, get_now
from tests.helpers import requires_database
from tests.test_restaurants import (
    ADMIN,
    approve_as_admin,
    create_catalog,
    csrf,
    make_complete,
    restaurant_body,
    sign_in,
    signup,
)

pytestmark = requires_database

# A Monday at 13:00 in India. The clock is pinned here so "open now" is deterministic.
MONDAY_1PM = datetime(2026, 12, 21, 13, 0, tzinfo=RESTAURANT_TIMEZONE)
MONDAY_3AM = datetime(2026, 12, 21, 3, 0, tzinfo=RESTAURANT_TIMEZONE)
CUSTOMER = "diner@example.com"


@pytest.fixture
def pinned_clock() -> Iterator[None]:
    from app.main import app

    assert MONDAY_1PM.weekday() == 0
    app.dependency_overrides[get_now] = lambda: MONDAY_1PM
    yield
    app.dependency_overrides.pop(get_now, None)


@pytest.fixture
def catalog(client: TestClient, pinned_clock: None) -> tuple[str, str]:
    return create_catalog(client)


def owner_hours(open_monday: bool) -> dict:
    days = []
    for day in range(7):
        closed = day == 0 and not open_monday
        days.append(
            {
                "day_of_week": day,
                "is_closed": closed,
                "opens_at": None if closed else "10:00:00",
                "closes_at": None if closed else "22:30:00",
            }
        )
    return {"days": days}


def publish(
    client: TestClient,
    *,
    owner: str,
    name: str,
    category_id: str,
    cuisine_id: str,
    price: int = 2,
    dishes: tuple[tuple[str, str, str], ...] = (),
    open_monday: bool = True,
    accepting: bool = True,
) -> str:
    """Creates, completes, submits and approves a restaurant through the real APIs. Returns its id."""
    signup(client, owner)
    created = client.post(
        "/api/restaurants", json={**restaurant_body(name), "price_category": price}, headers=csrf(client)
    )
    assert created.status_code == 201, created.text
    restaurant_id = created.json()["id"]
    make_complete(client, restaurant_id, category_id, cuisine_id)
    hours = client.put(
        f"/api/restaurants/{restaurant_id}/hours", json=owner_hours(open_monday), headers=csrf(client)
    )
    assert hours.status_code == 200, hours.text

    menu_category = client.post(
        f"/api/restaurants/{restaurant_id}/menu/categories", json={"name": "Mains"}, headers=csrf(client)
    ).json()["id"]
    for dish_name, food_type, base_price in dishes:
        response = client.post(
            f"/api/restaurants/{restaurant_id}/menu/items",
            json={"food_category_id": menu_category, "name": dish_name, "food_type": food_type, "base_price": base_price},
            headers=csrf(client),
        )
        assert response.status_code == 201, response.text

    assert client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client)).status_code == 200
    approve_as_admin(client, restaurant_id)
    sign_in(client, owner)
    if accepting:
        assert client.patch(
            f"/api/restaurants/{restaurant_id}/availability",
            json={"is_accepting_orders": True},
            headers=csrf(client),
        ).status_code == 200
    return restaurant_id


def slug_for(client: TestClient, name: str) -> str:
    """Slugs carry a random suffix, so tests look them up the way a visitor would."""
    items = client.get("/api/public/restaurants", params={"q": name}).json()["items"]
    assert items, f"{name} is not publicly listed"
    return items[0]["slug"]


def names(client: TestClient, **params: object) -> list[str]:
    response = client.get("/api/public/restaurants", params=params)
    assert response.status_code == 200, response.text
    return [item["name"] for item in response.json()["items"]]


STANDARD_DISHES = (("Butter Chicken", "non_veg", "320"), ("Paneer Tikka", "veg", "249"))


# ---- Visibility -------------------------------------------------------------------------------------


def test_only_approved_restaurants_are_listed(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="a@example.com", name="Approved House", category_id=category_id, cuisine_id=cuisine_id)

    # A registered but never-submitted restaurant must stay invisible to visitors.
    signup(client, "draft@example.com")
    client.post("/api/restaurants", json=restaurant_body("Draft Only"), headers=csrf(client))

    client.cookies.clear()  # a visitor: no session at all
    assert names(client) == ["Approved House"]


def test_suspended_restaurant_disappears_from_listing_and_detail(
    client: TestClient, catalog: tuple[str, str]
) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="gone@example.com", name="Soon Closed", category_id=category_id, cuisine_id=cuisine_id)
    slug = slug_for(client, "Soon Closed")
    restaurant_id = client.get("/api/public/restaurants", params={"q": "Soon Closed"}).json()["items"][0]["id"]
    sign_in(client, ADMIN)  # the catalog fixture already created the platform admin
    suspended = client.post(
        f"/api/admin/restaurants/{restaurant_id}/suspend",
        json={"reason": "Investigating a complaint"},
        headers=csrf(client),
    )
    assert suspended.status_code == 200, suspended.text

    client.cookies.clear()
    assert names(client) == []
    assert client.get(f"/api/public/restaurants/{slug}").status_code == 404


def test_detail_for_unknown_slug_is_not_found(client: TestClient, pinned_clock: None) -> None:
    response = client.get("/api/public/restaurants/no-such-place")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# ---- Search -----------------------------------------------------------------------------------------


def test_search_matches_names_dishes_and_cuisines(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(
        client,
        owner="s1@example.com",
        name="Spice Route",
        category_id=category_id,
        cuisine_id=cuisine_id,
        dishes=STANDARD_DISHES,
    )
    publish(client, owner="s2@example.com", name="Harbour Grill", category_id=category_id, cuisine_id=cuisine_id)

    assert names(client, q="spice") == ["Spice Route"]  # restaurant name
    assert names(client, q="butter chicken") == ["Spice Route"]  # dish name
    assert sorted(names(client, q="north indian")) == ["Harbour Grill", "Spice Route"]  # cuisine name
    assert names(client, q="fine dining") == ["Harbour Grill", "Spice Route"]  # category name


def test_search_treats_wildcards_literally(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="w@example.com", name="Wild Kitchen", category_id=category_id, cuisine_id=cuisine_id)
    # Without escaping, "%" and "_" would match every restaurant.
    assert names(client, q="%") == []
    assert names(client, q="_") == []
    assert names(client, q="wild") == ["Wild Kitchen"]


# ---- Filters and sorting ----------------------------------------------------------------------------


def test_price_and_cuisine_filters(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="p1@example.com", name="Budget Bites", category_id=category_id, cuisine_id=cuisine_id, price=1)
    publish(client, owner="p4@example.com", name="Fine Table", category_id=category_id, cuisine_id=cuisine_id, price=4)
    cuisine_slug = client.get("/api/catalog/cuisines").json()[0]["slug"]

    assert names(client, price=[4]) == ["Fine Table"]
    assert names(client, price=[1, 4]) == ["Budget Bites", "Fine Table"]
    assert sorted(names(client, cuisine=[cuisine_slug])) == ["Budget Bites", "Fine Table"]
    assert names(client, cuisine=["no-such-cuisine"]) == []


def test_veg_filter_needs_a_veg_dish(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(
        client,
        owner="v1@example.com",
        name="Veg Corner",
        category_id=category_id,
        cuisine_id=cuisine_id,
        dishes=STANDARD_DISHES,
    )
    publish(
        client,
        owner="v2@example.com",
        name="Meat Only",
        category_id=category_id,
        cuisine_id=cuisine_id,
        dishes=(("Mutton Rogan", "non_veg", "450"),),
    )
    assert names(client, has_veg=True) == ["Veg Corner"]


def test_open_now_uses_hours_and_the_accepting_switch(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="o1@example.com", name="Open Late", category_id=category_id, cuisine_id=cuisine_id)
    publish(
        client,
        owner="o2@example.com",
        name="Paused Kitchen",
        category_id=category_id,
        cuisine_id=cuisine_id,
        accepting=False,
    )
    publish(
        client,
        owner="o3@example.com",
        name="Shut Mondays",
        category_id=category_id,
        cuisine_id=cuisine_id,
        open_monday=False,
    )

    assert names(client, open_now=True) == ["Open Late"]
    card = client.get("/api/public/restaurants", params={"q": "Open Late"}).json()["items"][0]
    assert card["is_open_now"] is True
    assert client.get("/api/public/restaurants", params={"q": "Shut Mondays"}).json()["items"][0]["is_open_now"] is False


def test_open_now_follows_the_clock(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="c1@example.com", name="Daytime Diner", category_id=category_id, cuisine_id=cuisine_id)

    from app.main import app

    app.dependency_overrides[get_now] = lambda: MONDAY_3AM  # before opening time
    try:
        assert names(client, open_now=True) == []
    finally:
        app.dependency_overrides[get_now] = lambda: MONDAY_1PM


def test_sorting_and_pagination(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="z@example.com", name="Zesty", category_id=category_id, cuisine_id=cuisine_id, price=3)
    publish(client, owner="a@example.com", name="Alpha", category_id=category_id, cuisine_id=cuisine_id, price=1)

    assert names(client, sort="name") == ["Alpha", "Zesty"]
    assert names(client, sort="price_high") == ["Zesty", "Alpha"]

    page = client.get("/api/public/restaurants", params={"limit": 1, "offset": 0}).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1


# ---- Detail -----------------------------------------------------------------------------------------


def test_detail_shows_hours_menu_and_orderability(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    restaurant_id = publish(
        client,
        owner="d@example.com",
        name="Menu Showcase",
        category_id=category_id,
        cuisine_id=cuisine_id,
        dishes=STANDARD_DISHES,
    )
    menu = client.get(f"/api/restaurants/{restaurant_id}/menu").json()
    chicken = next(item for item in menu["categories"][0]["items"] if item["name"] == "Butter Chicken")
    assert client.put(
        f"/api/restaurants/{restaurant_id}/menu/items/{chicken['id']}/inventory",
        json={"quantity": 0},
        headers=csrf(client),
    ).status_code == 200

    slug = slug_for(client, "Menu Showcase")
    client.cookies.clear()
    detail = client.get(f"/api/public/restaurants/{slug}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["is_favourite"] is None  # visitors get no personal flags
    assert body["operating_hours"][0] == {"day_of_week": 0, "is_closed": False, "opens_at": "10:00", "closes_at": "22:30"}
    dishes = {item["name"]: item for item in body["menu"]["categories"][0]["items"]}
    assert dishes["Butter Chicken"]["orderable"] is False  # sold out
    assert dishes["Paneer Tikka"]["orderable"] is True


def test_detail_of_a_draft_is_hidden_even_by_slug(client: TestClient, pinned_clock: None) -> None:
    signup(client, "hidden@example.com")
    client.post("/api/restaurants", json=restaurant_body("Secret Draft"), headers=csrf(client))
    client.cookies.clear()
    assert client.get("/api/public/restaurants/secret-draft").status_code == 404


# ---- Homepage ---------------------------------------------------------------------------------------


def test_homepage_sections(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    publish(client, owner="h1@example.com", name="Home Open", category_id=category_id, cuisine_id=cuisine_id)
    publish(client, owner="h2@example.com", name="Home Paused", category_id=category_id, cuisine_id=cuisine_id, accepting=False)

    home = client.get("/api/public/home").json()
    assert [tile["name"] for tile in home["categories"]] == ["Fine Dining"]
    assert home["categories"][0]["restaurant_count"] == 2
    assert [item["name"] for item in home["open_now"]] == ["Home Open"]
    assert sorted(item["name"] for item in home["newly_added"]) == ["Home Open", "Home Paused"]


# ---- Favourites -------------------------------------------------------------------------------------


def test_favourites_require_sign_in(client: TestClient, pinned_clock: None) -> None:
    assert client.get("/api/favourites").status_code == 401
    response = client.put("/api/favourites/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 401


def test_save_list_and_remove_a_favourite(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    restaurant_id = publish(client, owner="f1@example.com", name="Saved Place", category_id=category_id, cuisine_id=cuisine_id)
    publish(client, owner="f2@example.com", name="Not Saved", category_id=category_id, cuisine_id=cuisine_id)

    signup(client, CUSTOMER)
    assert client.put(f"/api/favourites/{restaurant_id}", headers=csrf(client)).status_code == 204
    assert client.put(f"/api/favourites/{restaurant_id}", headers=csrf(client)).status_code == 204  # idempotent

    saved = client.get("/api/favourites").json()
    assert [item["name"] for item in saved["items"]] == ["Saved Place"]
    assert saved["items"][0]["is_favourite"] is True
    assert saved["total"] == 1

    flags = {
        item["name"]: item["is_favourite"]
        for item in client.get("/api/public/restaurants").json()["items"]
    }
    assert flags == {"Not Saved": False, "Saved Place": True}

    assert client.delete(f"/api/favourites/{restaurant_id}", headers=csrf(client)).status_code == 204
    assert client.delete(f"/api/favourites/{restaurant_id}", headers=csrf(client)).status_code == 204
    assert client.get("/api/favourites").json()["total"] == 0


def test_cannot_save_a_restaurant_visitors_cannot_see(client: TestClient, catalog: tuple[str, str]) -> None:
    signup(client, "owner-draft@example.com")
    draft_id = client.post("/api/restaurants", json=restaurant_body("Hidden"), headers=csrf(client)).json()["id"]
    signup(client, CUSTOMER)
    response = client.put(f"/api/favourites/{draft_id}", headers=csrf(client))
    assert response.status_code == 404


def test_suspended_restaurant_drops_out_of_favourites(client: TestClient, catalog: tuple[str, str]) -> None:
    category_id, cuisine_id = catalog
    restaurant_id = publish(client, owner="g@example.com", name="Went Dark", category_id=category_id, cuisine_id=cuisine_id)
    signup(client, CUSTOMER)
    client.put(f"/api/favourites/{restaurant_id}", headers=csrf(client))
    assert client.get("/api/favourites").json()["total"] == 1

    sign_in(client, ADMIN)  # the catalog fixture already created the platform admin
    client.post(
        f"/api/admin/restaurants/{restaurant_id}/suspend", json={"reason": "Temporary review"}, headers=csrf(client)
    )
    sign_in(client, CUSTOMER)
    assert client.get("/api/favourites").json()["total"] == 0
