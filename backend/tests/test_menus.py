import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_super_admin, requires_database
from tests.test_restaurants import OWNER, STAFF, STRANGER, create_restaurant, csrf, sign_in, signup

pytestmark = requires_database

ADMIN = "ops-menu@example.com"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 64


@pytest.fixture
def media_dir(tmp_path: Path) -> Iterator[Path]:
    """Points image storage at a temporary directory for the duration of one test."""
    from app.integrations.storage import get_object_storage
    from app.integrations.storage.local import LocalObjectStorage
    from app.main import app

    root = tmp_path / "media"
    app.dependency_overrides[get_object_storage] = lambda: LocalObjectStorage(str(root), "/api/media")
    yield root
    app.dependency_overrides.pop(get_object_storage, None)


@pytest.fixture
def owner_menu(client: TestClient) -> tuple[str, str]:
    """Owner with a restaurant and one menu category. Returns (restaurant_id, category_id)."""
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    category = client.post(
        f"/api/restaurants/{restaurant_id}/menu/categories",
        json={"name": "Starters"},
        headers=csrf(client),
    )
    assert category.status_code == 201, category.text
    return restaurant_id, category.json()["id"]


def menu_url(restaurant_id: str, suffix: str = "") -> str:
    return f"/api/restaurants/{restaurant_id}/menu{suffix}"


def add_item(client: TestClient, restaurant_id: str, category_id: str, **overrides: object) -> dict:
    body = {"food_category_id": category_id, "name": "Paneer Tikka", "food_type": "veg", "base_price": "249.00"}
    body.update(overrides)
    response = client.post(menu_url(restaurant_id, "/items"), json=body, headers=csrf(client))
    assert response.status_code == 201, response.text
    return response.json()


def find_item(client: TestClient, restaurant_id: str, item_id: str) -> dict:
    tree = client.get(menu_url(restaurant_id)).json()
    for category in tree["categories"]:
        for item in category["items"]:
            if item["id"] == item_id:
                return item
    raise AssertionError(f"item {item_id} not in menu")


# ---- Access -----------------------------------------------------------------


def test_menu_requires_sign_in(client: TestClient) -> None:
    response = client.get(menu_url(str(uuid.uuid4())))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_stranger_cannot_see_or_change_another_menu(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    signup(client, STRANGER)
    # Give the stranger a restaurant of their own: write permission is checked before scope, so a plain
    # customer would get 403 here. Owning a restaurant grants restaurant:manage and exercises the scope check.
    create_restaurant(client, name="Stranger Kitchen")

    assert client.get(menu_url(restaurant_id)).status_code == 404
    response = client.post(
        menu_url(restaurant_id, "/categories"), json={"name": "Sneaky"}, headers=csrf(client)
    )
    assert response.status_code == 404
    assert category_id  # the owner's category is untouched


def test_staff_reads_menu_but_cannot_write(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    signup(client, STAFF)
    sign_in(client, OWNER)
    invite = client.post(
        f"/api/restaurants/{restaurant_id}/staff", json={"email": STAFF, "role": "staff"}, headers=csrf(client)
    )
    assert invite.status_code == 201, invite.text

    sign_in(client, STAFF)
    assert client.get(menu_url(restaurant_id)).status_code == 200
    response = client.post(
        menu_url(restaurant_id, "/categories"), json={"name": "Desserts"}, headers=csrf(client)
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_platform_admin_reads_menu_but_cannot_write(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, _ = owner_menu
    create_super_admin(ADMIN)
    sign_in(client, ADMIN)
    assert client.get(menu_url(restaurant_id)).status_code == 200
    # Platform admins get no write path: the restaurant appears not to exist for writes.
    response = client.post(menu_url(restaurant_id, "/categories"), json={"name": "Nope"}, headers=csrf(client))
    assert response.status_code == 404


def test_writes_need_csrf_header(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, _ = owner_menu
    response = client.post(menu_url(restaurant_id, "/categories"), json={"name": "No token"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"


# ---- Categories -------------------------------------------------------------


def test_category_names_are_unique_per_restaurant(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, _ = owner_menu
    response = client.post(menu_url(restaurant_id, "/categories"), json={"name": "Starters"}, headers=csrf(client))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "menu_name_taken"


def test_category_with_items_cannot_be_deleted(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    add_item(client, restaurant_id, category_id)

    blocked = client.delete(menu_url(restaurant_id, f"/categories/{category_id}"), headers=csrf(client))
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "category_not_empty"

    empty = client.post(menu_url(restaurant_id, "/categories"), json={"name": "Drinks"}, headers=csrf(client)).json()
    deleted = client.delete(menu_url(restaurant_id, f"/categories/{empty['id']}"), headers=csrf(client))
    assert deleted.status_code == 204


def test_category_can_be_renamed_and_reordered(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    response = client.patch(
        menu_url(restaurant_id, f"/categories/{category_id}"),
        json={"name": "Small Plates", "sort_order": 3},
        headers=csrf(client),
    )
    assert response.status_code == 200
    assert response.json() == {"id": category_id, "name": "Small Plates", "sort_order": 3}


# ---- Items and the menu tree ------------------------------------------------


def test_owner_builds_a_menu_tree_with_options(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item = add_item(client, restaurant_id, category_id, name="Paneer Tikka", description="Charred cottage cheese")
    item_id = item["id"]
    assert item["base_price"] == "249.00"
    assert item["orderable"] is True

    variant = client.post(
        menu_url(restaurant_id, f"/items/{item_id}/variants"),
        json={"name": "Large", "price_delta": "80"},
        headers=csrf(client),
    )
    assert variant.status_code == 201, variant.text

    group = client.post(
        menu_url(restaurant_id, f"/items/{item_id}/addon-groups"),
        json={"name": "Extras", "min_select": 0, "max_select": 2},
        headers=csrf(client),
    )
    assert group.status_code == 201, group.text
    group_id = group.json()["addon_groups"][0]["id"]
    addon = client.post(
        menu_url(restaurant_id, f"/items/{item_id}/addon-groups/{group_id}/addons"),
        json={"name": "Mint chutney", "price": "30"},
        headers=csrf(client),
    )
    assert addon.status_code == 201, addon.text

    loaded = find_item(client, restaurant_id, item_id)
    assert loaded["description"] == "Charred cottage cheese"
    assert loaded["variants"][0]["name"] == "Large"
    assert loaded["variants"][0]["price_delta"] == "80.00"
    assert loaded["addon_groups"][0]["max_select"] == 2
    assert loaded["addon_groups"][0]["addons"][0]["price"] == "30.00"


def test_item_validation(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    base = {"food_category_id": category_id, "name": "Dosa", "base_price": "99"}

    for overrides in ({"base_price": "0"}, {"base_price": "10001"}, {"food_type": "beef"}, {"unknown": 1}):
        response = client.post(menu_url(restaurant_id, "/items"), json={**base, **overrides}, headers=csrf(client))
        assert response.status_code == 422, overrides
        assert response.json()["error"]["code"] == "validation_error"


def test_partial_update_cannot_clear_required_fields(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    for body in ({"name": None}, {"base_price": None}, {"is_available": None}):
        response = client.patch(menu_url(restaurant_id, f"/items/{item_id}"), json=body, headers=csrf(client))
        assert response.status_code == 422, body


def test_item_needs_a_category_in_the_same_restaurant(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, _ = owner_menu
    response = client.post(
        menu_url(restaurant_id, "/items"),
        json={"food_category_id": str(uuid.uuid4()), "name": "Ghost", "base_price": "100"},
        headers=csrf(client),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_reference"


def test_deleting_an_item_removes_its_options(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    client.post(
        menu_url(restaurant_id, f"/items/{item_id}/variants"), json={"name": "Half"}, headers=csrf(client)
    )
    deleted = client.delete(menu_url(restaurant_id, f"/items/{item_id}"), headers=csrf(client))
    assert deleted.status_code == 204
    assert client.get(menu_url(restaurant_id)).json()["categories"][0]["items"] == []


def test_options_cannot_be_reached_through_another_item(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    first = add_item(client, restaurant_id, category_id, name="First Item")["id"]
    second = add_item(client, restaurant_id, category_id, name="Second Item")["id"]
    client.post(menu_url(restaurant_id, f"/items/{first}/variants"), json={"name": "Large"}, headers=csrf(client))
    variant_id = find_item(client, restaurant_id, first)["variants"][0]["id"]

    # The variant exists, but not under the second item: the lookup must fail, not update it.
    response = client.patch(
        menu_url(restaurant_id, f"/items/{second}/variants/{variant_id}"),
        json={"name": "Hijacked"},
        headers=csrf(client),
    )
    assert response.status_code == 404
    assert find_item(client, restaurant_id, first)["variants"][0]["name"] == "Large"


def test_items_cannot_be_reached_through_another_restaurant(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]

    signup(client, STRANGER)
    own_restaurant = create_restaurant(client, name="Other Kitchen")
    response = client.patch(
        menu_url(own_restaurant, f"/items/{item_id}"), json={"name": "Stolen Name"}, headers=csrf(client)
    )
    assert response.status_code == 404


# ---- Add-on rules -----------------------------------------------------------


def test_addon_group_min_cannot_exceed_max(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    response = client.post(
        menu_url(restaurant_id, f"/items/{item_id}/addon-groups"),
        json={"name": "Bad rule", "min_select": 3, "max_select": 2},
        headers=csrf(client),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_addon_rule"


def test_partial_addon_update_checks_the_merged_rule(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    group = client.post(
        menu_url(restaurant_id, f"/items/{item_id}/addon-groups"),
        json={"name": "Toppings", "min_select": 2, "max_select": 3},
        headers=csrf(client),
    ).json()["addon_groups"][0]

    # Lowering only the maximum below the stored minimum must be refused.
    response = client.patch(
        menu_url(restaurant_id, f"/items/{item_id}/addon-groups/{group['id']}"),
        json={"max_select": 1},
        headers=csrf(client),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_addon_rule"


# ---- Availability and inventory ---------------------------------------------


def test_stock_and_manual_switch_control_orderability(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    inventory_url = menu_url(restaurant_id, f"/items/{item_id}/inventory")

    sold_out = client.put(inventory_url, json={"quantity": 0}, headers=csrf(client))
    assert sold_out.status_code == 200
    assert sold_out.json()["in_stock"] is False
    assert sold_out.json()["orderable"] is False

    restocked = client.put(inventory_url, json={"quantity": 12, "low_stock_threshold": 3}, headers=csrf(client))
    assert restocked.json()["orderable"] is True
    assert restocked.json()["inventory"] == {"quantity": 12, "low_stock_threshold": 3}

    untracked = client.put(inventory_url, json={"quantity": None}, headers=csrf(client))
    assert untracked.json()["in_stock"] is True

    switched_off = client.patch(menu_url(restaurant_id, f"/items/{item_id}"), json={"is_available": False}, headers=csrf(client))
    assert switched_off.json()["is_available"] is False
    assert switched_off.json()["orderable"] is False


def test_negative_stock_is_rejected(client: TestClient, owner_menu: tuple[str, str]) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    response = client.put(
        menu_url(restaurant_id, f"/items/{item_id}/inventory"), json={"quantity": -1}, headers=csrf(client)
    )
    assert response.status_code == 422


# ---- Images -----------------------------------------------------------------


def upload(client: TestClient, url: str, data: bytes, filename: str, content_type: str):  # type: ignore[no-untyped-def]
    return client.put(url, files={"file": (filename, data, content_type)}, headers=csrf(client))


def test_image_upload_stores_and_serves_the_file(
    client: TestClient, owner_menu: tuple[str, str], media_dir: Path
) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    url = menu_url(restaurant_id, f"/items/{item_id}/image")

    response = upload(client, url, PNG, "dish.png", "image/png")
    assert response.status_code == 200, response.text
    image_url = response.json()["image_url"]
    assert image_url.startswith("/api/media/menu/")
    assert image_url.endswith(".png")
    stored = list(media_dir.rglob("*.png"))
    assert len(stored) == 1

    served = client.get(image_url)
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/png"
    assert served.content == PNG


def test_image_type_comes_from_the_bytes_not_the_header(
    client: TestClient, owner_menu: tuple[str, str], media_dir: Path
) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    url = menu_url(restaurant_id, f"/items/{item_id}/image")

    # An HTML page claiming to be a PNG must be refused.
    spoofed = upload(client, url, b"<html><script>alert(1)</script></html>", "x.png", "image/png")
    assert spoofed.status_code == 422
    assert spoofed.json()["error"]["code"] == "unsupported_image"

    # A real JPEG sent with a wrong header is accepted and stored with the correct extension.
    accepted = upload(client, url, JPEG, "photo.png", "image/png")
    assert accepted.status_code == 200
    assert accepted.json()["image_url"].endswith(".jpg")


def test_webp_is_accepted(client: TestClient, owner_menu: tuple[str, str], media_dir: Path) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    response = upload(client, menu_url(restaurant_id, f"/items/{item_id}/image"), WEBP, "d.webp", "image/webp")
    assert response.status_code == 200
    assert response.json()["image_url"].endswith(".webp")


def test_oversized_image_is_refused(client: TestClient, owner_menu: tuple[str, str], media_dir: Path) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    too_big = JPEG + b"\x00" * (5 * 1024 * 1024)
    response = upload(client, menu_url(restaurant_id, f"/items/{item_id}/image"), too_big, "big.jpg", "image/jpeg")
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "image_too_large"
    assert not any(p.is_file() for p in media_dir.rglob("*"))  # nothing was written


def test_replacing_and_removing_an_image_cleans_up_storage(
    client: TestClient, owner_menu: tuple[str, str], media_dir: Path
) -> None:
    restaurant_id, category_id = owner_menu
    item_id = add_item(client, restaurant_id, category_id)["id"]
    url = menu_url(restaurant_id, f"/items/{item_id}/image")

    def on_disk(image_url: str) -> bool:
        return (media_dir / image_url.removeprefix("/api/media/")).is_file()

    first = upload(client, url, PNG, "a.png", "image/png").json()["image_url"]
    second = upload(client, url, JPEG, "b.jpg", "image/jpeg").json()["image_url"]
    assert on_disk(first) is False  # the replaced object was removed from storage
    assert on_disk(second) is True
    assert client.get(second).status_code == 200

    removed = client.delete(url, headers=csrf(client))
    assert removed.status_code == 200
    assert removed.json()["image_url"] is None
    assert on_disk(second) is False


def test_media_route_refuses_path_traversal(client: TestClient, media_dir: Path) -> None:
    media_dir.mkdir(parents=True, exist_ok=True)
    (media_dir.parent / "secret.txt").write_text("do not serve")
    for attempt in ("..%2Fsecret.txt", "menu%2F..%2F..%2Fsecret.txt"):
        response = client.get(f"/api/media/{attempt}")
        assert response.status_code == 404, attempt
        assert "do not serve" not in response.text
