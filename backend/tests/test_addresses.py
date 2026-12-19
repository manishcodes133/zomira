from fastapi.testclient import TestClient

from tests.commerce_helpers import ADDRESS, create_address, sign_up_customer
from tests.test_restaurants import csrf, signup
from tests.helpers import requires_database

pytestmark = requires_database


def test_addresses_require_sign_in(client: TestClient) -> None:
    assert client.get("/api/addresses").status_code == 401
    assert client.post("/api/addresses", json=ADDRESS).status_code == 401


def test_first_address_becomes_default_and_default_sorts_first(client: TestClient) -> None:
    sign_up_customer(client)
    first = create_address(client, label="Home")
    second = create_address(client, label="Office")

    listed = client.get("/api/addresses").json()
    assert [entry["id"] for entry in listed] == [first, second]
    assert listed[0]["is_default"] is True
    assert listed[1]["is_default"] is False


def test_making_another_address_the_default_moves_the_flag(client: TestClient) -> None:
    sign_up_customer(client)
    create_address(client, label="Home")
    office = create_address(client, label="Office")

    patched = client.patch(f"/api/addresses/{office}", json={"is_default": True}, headers=csrf(client))
    assert patched.status_code == 200, patched.text
    defaults = [entry for entry in client.get("/api/addresses").json() if entry["is_default"]]
    assert [entry["id"] for entry in defaults] == [office]


def test_editing_keeps_other_fields(client: TestClient) -> None:
    sign_up_customer(client)
    address = create_address(client)
    response = client.patch(f"/api/addresses/{address}", json={"line2": "Flat 4B"}, headers=csrf(client))
    assert response.status_code == 200, response.text
    assert response.json()["line2"] == "Flat 4B"
    assert response.json()["line1"] == ADDRESS["line1"]


def test_invalid_postal_code_and_cleared_required_field_are_rejected(client: TestClient) -> None:
    sign_up_customer(client)
    bad_pin = client.post("/api/addresses", json={**ADDRESS, "postal_code": "4000"}, headers=csrf(client))
    assert bad_pin.status_code == 422
    assert bad_pin.json()["error"]["code"] == "validation_error"

    address = create_address(client)
    cleared = client.patch(f"/api/addresses/{address}", json={"city": None}, headers=csrf(client))
    assert cleared.status_code == 422


def test_another_customer_cannot_see_or_change_an_address(client: TestClient) -> None:
    sign_up_customer(client)
    address = create_address(client)

    signup(client, "other@example.com")
    assert client.get("/api/addresses").json() == []
    assert client.patch(f"/api/addresses/{address}", json={"line2": "x"}, headers=csrf(client)).status_code == 404
    assert client.delete(f"/api/addresses/{address}", headers=csrf(client)).status_code == 404


def test_delete_removes_the_address(client: TestClient) -> None:
    sign_up_customer(client)
    address = create_address(client)
    assert client.delete(f"/api/addresses/{address}", headers=csrf(client)).status_code == 204
    assert client.get("/api/addresses").json() == []


def test_address_limit_is_enforced(client: TestClient) -> None:
    sign_up_customer(client)
    for index in range(10):
        create_address(client, label=f"Place {index}")
    response = client.post("/api/addresses", json={**ADDRESS, "label": "One too many"}, headers=csrf(client))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "address_limit_reached"


def test_writes_need_the_csrf_header(client: TestClient) -> None:
    sign_up_customer(client)
    response = client.post("/api/addresses", json=ADDRESS)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"
