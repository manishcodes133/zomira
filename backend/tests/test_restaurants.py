import uuid

import psycopg
from fastapi.testclient import TestClient

from tests.helpers import TEST_PASSWORD, create_super_admin, requires_database, sync_database_url

pytestmark = requires_database

OWNER = "owner@example.com"
STAFF = "staff@example.com"
STRANGER = "stranger@example.com"
ADMIN = "ops@example.com"

FULL_HOURS = {
    "days": [
        {"day_of_week": day, "is_closed": False, "opens_at": "10:00:00", "closes_at": "22:30:00"} for day in range(7)
    ]
}


def restaurant_body(name: str = "Spice Route") -> dict:
    return {
        "name": name,
        "phone": "9876543210",
        "address_line1": "12 MG Road",
        "city": "Bengaluru",
        "state": "Karnataka",
        "postal_code": "560001",
        "price_category": 2,
        "avg_prep_time_minutes": 30,
        "min_order_amount": "150.00",
    }


def signup(client: TestClient, email: str) -> None:
    client.cookies.clear()  # registering while signed in would need a CSRF header
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": TEST_PASSWORD, "full_name": "Test Person"},
    )
    assert response.status_code == 201, response.text


def sign_in(client: TestClient, email: str) -> None:
    client.cookies.clear()
    response = client.post("/api/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text


def csrf(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("zomira_csrf") or ""}


def create_catalog(client: TestClient) -> tuple[str, str]:
    """Creates one category and one cuisine as the platform admin. Returns their ids."""
    create_super_admin(ADMIN)
    sign_in(client, ADMIN)
    category = client.post("/api/admin/catalog/categories", json={"name": "Fine Dining"}, headers=csrf(client))
    cuisine = client.post("/api/admin/catalog/cuisines", json={"name": "North Indian"}, headers=csrf(client))
    assert category.status_code == 201 and cuisine.status_code == 201
    return category.json()["id"], cuisine.json()["id"]


def create_restaurant(client: TestClient, name: str = "Spice Route") -> str:
    response = client.post("/api/restaurants", json=restaurant_body(name), headers=csrf(client))
    assert response.status_code == 201, response.text
    return response.json()["id"]


def make_complete(client: TestClient, restaurant_id: str, category_id: str, cuisine_id: str) -> None:
    """Fills every field the submission checklist requires."""
    response = client.patch(
        f"/api/restaurants/{restaurant_id}",
        json={"description": "Family-run kitchen serving slow-cooked North Indian classics.", "fssai_license_number": "10015021000123"},
        headers=csrf(client),
    )
    assert response.status_code == 200, response.text
    assert client.put(f"/api/restaurants/{restaurant_id}/hours", json=FULL_HOURS, headers=csrf(client)).status_code == 200
    assert client.put(
        f"/api/restaurants/{restaurant_id}/categories", json={"ids": [category_id]}, headers=csrf(client)
    ).status_code == 200
    assert client.put(
        f"/api/restaurants/{restaurant_id}/cuisines", json={"ids": [cuisine_id]}, headers=csrf(client)
    ).status_code == 200


def audit_count(action: str) -> int:
    with psycopg.connect(sync_database_url()) as conn:
        row = conn.execute("SELECT count(*) FROM audit_logs WHERE action = %s", (action,)).fetchone()
    return int(row[0])


def approve_as_admin(client: TestClient, restaurant_id: str) -> None:
    sign_in(client, ADMIN)
    response = client.post(f"/api/admin/restaurants/{restaurant_id}/approve", headers=csrf(client))
    assert response.status_code == 200, response.text


# ---- Registration and profile ----------------------------------------------------------------------

def test_signed_in_user_can_register_restaurant_as_draft(client: TestClient) -> None:
    signup(client, OWNER)

    response = client.post("/api/restaurants", json=restaurant_body(), headers=csrf(client))

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "draft"
    assert body["my_role"] == "owner"
    assert body["currency"] == "INR"
    assert body["is_accepting_orders"] is False
    assert body["min_order_amount"] == "150.00"
    assert body["slug"].startswith("spice-route-")
    # Creating a restaurant grants the owner role, which shows up in the profile.
    assert "restaurant_owner" in client.get("/api/users/me").json()["roles"]


def test_restaurant_registration_requires_authentication(client: TestClient) -> None:
    response = client.post("/api/restaurants", json=restaurant_body())

    assert response.status_code == 401


def test_registration_validates_pin_code_and_coordinates(client: TestClient) -> None:
    signup(client, OWNER)

    bad_pin = client.post("/api/restaurants", json={**restaurant_body(), "postal_code": "012345"}, headers=csrf(client))
    half_coordinates = client.post(
        "/api/restaurants", json={**restaurant_body(), "latitude": 12.97}, headers=csrf(client)
    )

    assert bad_pin.status_code == 422
    assert half_coordinates.status_code == 422


def test_owner_can_update_profile_and_null_required_field_is_rejected(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)

    ok = client.patch(f"/api/restaurants/{restaurant_id}", json={"city": "Mysuru"}, headers=csrf(client))
    null_name = client.patch(f"/api/restaurants/{restaurant_id}", json={"name": None}, headers=csrf(client))

    assert ok.status_code == 200 and ok.json()["city"] == "Mysuru"
    assert null_name.status_code == 422


def test_my_restaurants_lists_owned_restaurants_with_role(client: TestClient) -> None:
    signup(client, OWNER)
    create_restaurant(client, "First Place")
    create_restaurant(client, "Second Place")

    response = client.get("/api/restaurants/mine?limit=1")

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["my_role"] == "owner"


# ---- Operating hours, catalog links ---------------------------------------------------------------------

def test_hours_must_cover_every_day_exactly_once(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    six_days = {"days": FULL_HOURS["days"][:6]}
    duplicate = {"days": FULL_HOURS["days"][:6] + [FULL_HOURS["days"][0]]}

    assert client.put(f"/api/restaurants/{restaurant_id}/hours", json=six_days, headers=csrf(client)).status_code == 422
    assert client.put(f"/api/restaurants/{restaurant_id}/hours", json=duplicate, headers=csrf(client)).status_code == 422


def test_hours_reject_closing_before_opening_and_inconsistent_closed_days(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    backwards = {"days": [{**FULL_HOURS["days"][0], "opens_at": "22:00:00", "closes_at": "10:00:00"}] + FULL_HOURS["days"][1:]}
    closed_with_times = {
        "days": [{"day_of_week": 0, "is_closed": True, "opens_at": "10:00:00", "closes_at": "11:00:00"}]
        + FULL_HOURS["days"][1:]
    }

    assert client.put(f"/api/restaurants/{restaurant_id}/hours", json=backwards, headers=csrf(client)).status_code == 422
    assert client.put(
        f"/api/restaurants/{restaurant_id}/hours", json=closed_with_times, headers=csrf(client)
    ).status_code == 422


def test_hours_round_trip_in_restaurant_response(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)

    response = client.put(f"/api/restaurants/{restaurant_id}/hours", json=FULL_HOURS, headers=csrf(client))

    days = response.json()["operating_hours"]
    assert [d["day_of_week"] for d in days] == list(range(7))
    assert days[0]["opens_at"] == "10:00:00"


def test_unknown_catalog_reference_is_rejected(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)

    response = client.put(
        f"/api/restaurants/{restaurant_id}/categories",
        json={"ids": [str(uuid.uuid4())]},
        headers=csrf(client),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_reference"


def test_public_catalog_lists_active_items_for_any_signed_in_user(client: TestClient) -> None:
    category_id, _ = create_catalog(client)
    signup(client, OWNER)

    response = client.get("/api/catalog/categories")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [category_id]


def test_catalog_administration_is_admin_only_and_names_are_unique(client: TestClient) -> None:
    create_catalog(client)
    signup(client, OWNER)
    forbidden = client.post("/api/admin/catalog/cuisines", json={"name": "Thai"}, headers=csrf(client))
    sign_in(client, ADMIN)
    duplicate = client.post("/api/admin/catalog/cuisines", json={"name": "North Indian"}, headers=csrf(client))

    assert forbidden.status_code == 403
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "catalog_name_taken"


# ---- Submission and review workflow -----------------------------------------------------------------------

def test_submit_reports_every_missing_requirement(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)

    response = client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client))

    assert response.status_code == 422
    missing = response.json()["error"]["details"]["missing"]
    assert any("description" in item for item in missing)
    assert "fssai_license_number" in missing
    assert "categories" in missing and "cuisines" in missing
    assert any("operating_hours" in item for item in missing)


def test_full_review_cycle_reject_then_resubmit_then_approve(client: TestClient) -> None:
    category_id, cuisine_id = create_catalog(client)
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    make_complete(client, restaurant_id, category_id, cuisine_id)

    submitted = client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client))
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "pending_approval"
    assert submitted.json()["submitted_at"] is not None

    again = client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client))
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "invalid_status_transition"

    sign_in(client, ADMIN)
    queue = client.get("/api/admin/restaurants?status=pending_approval").json()
    assert queue["total"] == 1 and queue["items"][0]["id"] == restaurant_id
    no_reason = client.post(f"/api/admin/restaurants/{restaurant_id}/reject", json={"reason": "no"}, headers=csrf(client))
    assert no_reason.status_code == 422
    rejected = client.post(
        f"/api/admin/restaurants/{restaurant_id}/reject",
        json={"reason": "FSSAI certificate is illegible, please upload a clear copy."},
        headers=csrf(client),
    )
    assert rejected.json()["status"] == "rejected"
    assert "illegible" in rejected.json()["rejection_reason"]

    sign_in(client, OWNER)
    resubmitted = client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client))
    assert resubmitted.json()["status"] == "pending_approval"
    assert resubmitted.json()["rejection_reason"] is None

    approve_as_admin(client, restaurant_id)
    assert audit_count("restaurant.approve") >= 1
    assert audit_count("restaurant.reject") >= 1


def test_only_approved_restaurants_can_accept_orders(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)

    response = client.patch(
        f"/api/restaurants/{restaurant_id}/availability",
        json={"is_accepting_orders": True},
        headers=csrf(client),
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "restaurant_not_approved"


def test_approved_restaurant_goes_live_and_can_toggle_availability(client: TestClient) -> None:
    category_id, cuisine_id = create_catalog(client)
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    make_complete(client, restaurant_id, category_id, cuisine_id)
    client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client))
    approve_as_admin(client, restaurant_id)

    sign_in(client, OWNER)
    on = client.patch(f"/api/restaurants/{restaurant_id}/availability", json={"is_accepting_orders": True}, headers=csrf(client))
    off = client.patch(f"/api/restaurants/{restaurant_id}/availability", json={"is_accepting_orders": False}, headers=csrf(client))

    assert on.json()["is_accepting_orders"] is True
    assert off.json()["is_accepting_orders"] is False


def test_legal_change_on_approved_restaurant_returns_it_to_review(client: TestClient) -> None:
    category_id, cuisine_id = create_catalog(client)
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    make_complete(client, restaurant_id, category_id, cuisine_id)
    client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client))
    approve_as_admin(client, restaurant_id)

    sign_in(client, OWNER)
    cosmetic = client.patch(f"/api/restaurants/{restaurant_id}", json={"description": "A brand new description that is long enough."}, headers=csrf(client))
    legal = client.patch(f"/api/restaurants/{restaurant_id}", json={"address_line1": "45 Residency Road"}, headers=csrf(client))

    assert cosmetic.json()["status"] == "approved"
    assert legal.json()["status"] == "pending_approval"


def test_suspend_requires_reason_and_takes_restaurant_offline(client: TestClient) -> None:
    category_id, cuisine_id = create_catalog(client)
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    make_complete(client, restaurant_id, category_id, cuisine_id)
    client.post(f"/api/restaurants/{restaurant_id}/submit", headers=csrf(client))
    approve_as_admin(client, restaurant_id)
    sign_in(client, OWNER)
    client.patch(f"/api/restaurants/{restaurant_id}/availability", json={"is_accepting_orders": True}, headers=csrf(client))

    sign_in(client, ADMIN)
    no_reason = client.post(f"/api/admin/restaurants/{restaurant_id}/suspend", json={"reason": "x"}, headers=csrf(client))
    suspended = client.post(
        f"/api/admin/restaurants/{restaurant_id}/suspend",
        json={"reason": "Repeated food safety complaints under investigation."},
        headers=csrf(client),
    )
    reactivated = client.post(f"/api/admin/restaurants/{restaurant_id}/reactivate", headers=csrf(client))

    assert no_reason.status_code == 422
    assert suspended.json()["status"] == "suspended"
    assert suspended.json()["is_accepting_orders"] is False
    assert reactivated.json()["status"] == "approved"


def test_admin_review_actions_are_forbidden_to_owners(client: TestClient) -> None:
    signup(client, OWNER)

    response = client.get("/api/admin/restaurants")

    assert response.status_code == 403


# ---- Access control ----------------------------------------------------------------------------------------

def test_non_members_cannot_see_or_change_a_restaurant(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    # The stranger runs their own restaurant, so they hold restaurant:manage. Only the scope check can stop them.
    signup(client, STRANGER)
    create_restaurant(client, "Another Kitchen")

    read = client.get(f"/api/restaurants/{restaurant_id}")
    write = client.patch(f"/api/restaurants/{restaurant_id}", json={"city": "Hacked"}, headers=csrf(client))

    assert read.status_code == 404
    assert write.status_code == 404


def test_platform_admin_can_read_but_not_edit_restaurants(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    create_super_admin(ADMIN)
    sign_in(client, ADMIN)

    read = client.get(f"/api/restaurants/{restaurant_id}")
    write = client.patch(f"/api/restaurants/{restaurant_id}", json={"city": "Pune"}, headers=csrf(client))

    assert read.status_code == 200
    assert read.json()["my_role"] == "admin"
    assert write.status_code == 404


def test_team_lifecycle_invite_promote_and_remove(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    signup(client, STAFF)
    sign_in(client, OWNER)

    invited = client.post(
        f"/api/restaurants/{restaurant_id}/staff", json={"email": STAFF}, headers=csrf(client)
    )
    assert invited.status_code == 201
    staff_user_id = invited.json()["user_id"]
    assert invited.json()["role"] == "staff"

    sign_in(client, STAFF)
    assert client.get(f"/api/restaurants/{restaurant_id}").json()["my_role"] == "staff"
    assert "restaurant_staff" in client.get("/api/users/me").json()["roles"]
    assert client.patch(f"/api/restaurants/{restaurant_id}", json={"city": "Pune"}, headers=csrf(client)).status_code == 403
    assert client.post(
        f"/api/restaurants/{restaurant_id}/staff", json={"email": STRANGER}, headers=csrf(client)
    ).status_code == 403

    sign_in(client, OWNER)
    promoted = client.patch(
        f"/api/restaurants/{restaurant_id}/staff/{staff_user_id}", json={"role": "manager"}, headers=csrf(client)
    )
    assert promoted.json()["role"] == "manager"

    sign_in(client, STAFF)
    assert client.patch(f"/api/restaurants/{restaurant_id}", json={"city": "Pune"}, headers=csrf(client)).status_code == 200

    sign_in(client, OWNER)
    removed = client.delete(f"/api/restaurants/{restaurant_id}/staff/{staff_user_id}", headers=csrf(client))
    assert removed.status_code == 204

    sign_in(client, STAFF)
    assert client.get(f"/api/restaurants/{restaurant_id}").status_code == 404
    assert "restaurant_staff" not in client.get("/api/users/me").json()["roles"]


def test_team_invitations_validate_targets_and_roles(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    signup(client, STAFF)
    sign_in(client, OWNER)

    unknown = client.post(
        f"/api/restaurants/{restaurant_id}/staff", json={"email": "nobody@example.com"}, headers=csrf(client)
    )
    self_invite = client.post(f"/api/restaurants/{restaurant_id}/staff", json={"email": OWNER}, headers=csrf(client))
    ownership = client.post(
        f"/api/restaurants/{restaurant_id}/staff", json={"email": STAFF, "role": "owner"}, headers=csrf(client)
    )
    client.post(f"/api/restaurants/{restaurant_id}/staff", json={"email": STAFF}, headers=csrf(client))
    duplicate = client.post(f"/api/restaurants/{restaurant_id}/staff", json={"email": STAFF}, headers=csrf(client))

    assert unknown.status_code == 404
    assert self_invite.status_code == 409 and self_invite.json()["error"]["code"] == "already_owner"
    assert ownership.status_code == 422
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "already_staff"


def test_managers_cannot_manage_the_team(client: TestClient) -> None:
    signup(client, OWNER)
    restaurant_id = create_restaurant(client)
    signup(client, STAFF)
    signup(client, STRANGER)  # the invite target
    sign_in(client, OWNER)
    invited = client.post(
        f"/api/restaurants/{restaurant_id}/staff", json={"email": STAFF, "role": "manager"}, headers=csrf(client)
    )
    assert invited.status_code == 201

    sign_in(client, STAFF)
    attempt = client.post(
        f"/api/restaurants/{restaurant_id}/staff", json={"email": STRANGER}, headers=csrf(client)
    )

    assert attempt.status_code == 403
