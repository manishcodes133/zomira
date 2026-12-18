from datetime import timedelta

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.api.deps import require_permissions
from app.core.permissions import PermissionCode
from app.main import app
from app.modules.auth import service as auth_service
from tests.helpers import (
    TEST_PASSWORD,
    create_super_admin,
    requires_database,
    set_user_active,
)

PROBE_PATH = "/api/_test/admin-probe"


def register(client: TestClient, email: str = "asha@example.com", password: str = TEST_PASSWORD):
    return client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": "Asha Verma"},
    )


def login(client: TestClient, email: str = "asha@example.com", password: str = TEST_PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def csrf_headers(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("zomira_csrf") or ""}


def refresh_with(client: TestClient, refresh_token: str, csrf: str) -> int:
    """Calls /api/auth/refresh with an explicit Cookie header, bypassing the client's cookie jar."""
    response = client.post(
        "/api/auth/refresh",
        headers={"Cookie": f"zomira_refresh={refresh_token}; zomira_csrf={csrf}", "X-CSRF-Token": csrf},
    )
    return response.status_code


pytestmark = requires_database


def test_register_creates_customer_and_sets_session_cookies(client: TestClient) -> None:
    response = register(client, email="Asha@Example.com")

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "asha@example.com"
    assert body["roles"] == ["customer"]
    assert "profile:read" in body["permissions"]
    assert "password" not in body and "password_hash" not in body
    assert client.cookies.get("zomira_access")
    assert client.cookies.get("zomira_refresh")
    assert client.cookies.get("zomira_csrf")


def test_register_rejects_duplicate_email_case_insensitively(client: TestClient) -> None:
    register(client, email="asha@example.com")
    client.cookies.clear()

    response = register(client, email="ASHA@example.com")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_register_validates_password_length(client: TestClient) -> None:
    response = register(client, password="short")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/users/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_login_then_me_returns_profile(client: TestClient) -> None:
    register(client)
    client.cookies.clear()

    assert login(client).status_code == 200
    me = client.get("/api/users/me")

    assert me.status_code == 200
    assert me.json()["email"] == "asha@example.com"


def test_wrong_password_and_unknown_email_return_identical_errors(client: TestClient) -> None:
    register(client)
    client.cookies.clear()

    wrong_password = login(client, password="not-the-password-x")
    unknown_email = login(client, email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_account_locks_after_repeated_failures(client: TestClient) -> None:
    register(client)
    client.cookies.clear()

    for _ in range(5):
        assert login(client, password="wrong-password-value").status_code == 401

    locked = login(client)  # correct password, but the account is locked
    assert locked.status_code == 423
    assert locked.json()["error"]["code"] == "account_locked"


def test_successful_login_resets_failure_counter(client: TestClient) -> None:
    register(client)
    client.cookies.clear()

    for _ in range(4):
        login(client, password="wrong-password-value")
    assert login(client).status_code == 200

    # After a success, four more failures must not lock the account (counter was reset).
    client.cookies.clear()
    for _ in range(4):
        assert login(client, password="wrong-password-value").status_code == 401
    assert login(client).status_code == 200


def test_suspended_account_cannot_sign_in(client: TestClient) -> None:
    register(client)
    client.cookies.clear()
    set_user_active("asha@example.com", False)

    response = login(client)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_suspended"


def test_logout_requires_csrf_header_when_session_cookies_present(client: TestClient) -> None:
    register(client)

    response = client.post("/api/auth/logout")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"


def test_logout_ends_session(client: TestClient) -> None:
    register(client)

    response = client.post("/api/auth/logout", headers=csrf_headers(client))

    assert response.status_code == 204
    assert client.get("/api/users/me").status_code == 401


def test_refresh_rotates_token_and_issues_new_access_token(client: TestClient) -> None:
    register(client)
    old_refresh = client.cookies.get("zomira_refresh")

    response = client.post("/api/auth/refresh", headers=csrf_headers(client))

    assert response.status_code == 204
    assert client.cookies.get("zomira_refresh") != old_refresh
    assert client.get("/api/users/me").status_code == 200


def test_refresh_without_cookie_is_unauthorized(client: TestClient) -> None:
    response = client.post("/api/auth/refresh", headers={"X-CSRF-Token": "x"})

    assert response.status_code == 401


def test_reusing_rotated_refresh_token_revokes_the_whole_session(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Remove the benign-race grace window so the replay is treated as theft.
    monkeypatch.setattr(auth_service, "REFRESH_REUSE_GRACE", timedelta(0))
    register(client)
    csrf = client.cookies.get("zomira_csrf") or ""
    stolen = client.cookies.get("zomira_refresh") or ""
    assert client.post("/api/auth/refresh", headers={"X-CSRF-Token": csrf}).status_code == 204
    legitimate = client.cookies.get("zomira_refresh") or ""
    client.cookies.clear()

    # Attacker replays the rotated token.
    assert refresh_with(client, stolen, csrf) == 401
    # The legitimate, newer token from the same family is now revoked too.
    assert refresh_with(client, legitimate, csrf) == 401


def test_rotated_refresh_token_within_grace_window_does_not_end_session(client: TestClient) -> None:
    # Two tabs refreshing at the same moment: the loser's token is rejected, but the session survives.
    register(client)
    csrf = client.cookies.get("zomira_csrf") or ""
    stale = client.cookies.get("zomira_refresh") or ""
    assert client.post("/api/auth/refresh", headers={"X-CSRF-Token": csrf}).status_code == 204
    fresh = client.cookies.get("zomira_refresh") or ""
    client.cookies.clear()

    assert refresh_with(client, stale, csrf) == 401
    assert refresh_with(client, fresh, csrf) == 204


def test_update_profile_changes_name_and_phone(client: TestClient) -> None:
    register(client)

    response = client.patch(
        "/api/users/me",
        json={"full_name": "Asha K. Verma", "phone": "+919876543210"},
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Asha K. Verma"
    assert response.json()["phone"] == "+919876543210"


def test_update_profile_null_phone_clears_it(client: TestClient) -> None:
    register(client)
    client.patch("/api/users/me", json={"phone": "9876543210"}, headers=csrf_headers(client))

    response = client.patch("/api/users/me", json={"phone": None}, headers=csrf_headers(client))

    assert response.status_code == 200
    assert response.json()["phone"] is None


def test_update_profile_rejects_invalid_phone_and_unknown_fields(client: TestClient) -> None:
    register(client)

    bad_phone = client.patch("/api/users/me", json={"phone": "12-34"}, headers=csrf_headers(client))
    unknown_field = client.patch("/api/users/me", json={"roles": ["super_admin"]}, headers=csrf_headers(client))

    assert bad_phone.status_code == 422
    assert unknown_field.status_code == 422


def test_profile_update_without_csrf_header_is_rejected(client: TestClient) -> None:
    register(client)

    response = client.patch("/api/users/me", json={"full_name": "Changed Name"})

    assert response.status_code == 403


@pytest.fixture
def admin_probe() -> None:
    """Temporary admin-only route to exercise require_permissions end to end."""

    async def probe() -> dict[str, bool]:
        return {"ok": True}

    app.add_api_route(
        PROBE_PATH,
        probe,
        methods=["GET"],
        dependencies=[Depends(require_permissions(PermissionCode.ADMIN_USERS_MANAGE))],
    )
    yield
    app.router.routes = [route for route in app.router.routes if getattr(route, "path", "") != PROBE_PATH]


def test_customer_is_forbidden_from_admin_only_route(client: TestClient, admin_probe: None) -> None:
    register(client)

    response = client.get(PROBE_PATH)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_super_admin_can_access_admin_only_route(client: TestClient, admin_probe: None) -> None:
    create_super_admin("ops@example.com")
    assert login(client, email="ops@example.com").status_code == 200

    response = client.get(PROBE_PATH)

    assert response.status_code == 200
    assert "admin:users:manage" in client.get("/api/users/me").json()["permissions"]


def test_unauthenticated_request_to_admin_route_is_unauthorized(client: TestClient, admin_probe: None) -> None:
    assert client.get(PROBE_PATH).status_code == 401
