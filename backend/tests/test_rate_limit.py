import asyncio

import pytest
from fastapi.testclient import TestClient

from app.core import rate_limit
from app.core.config import get_settings
from app.core.exceptions import RateLimitedError
from app.core.rate_limit import MemoryRateLimitBackend, enforce_rate_limit, reset_rate_limits
from tests.helpers import requires_database


@pytest.fixture(autouse=True)
def _fresh_limits() -> None:
    reset_rate_limits()


def test_memory_backend_counts_within_a_window_and_resets_in_the_next(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = {"now": 1_000_000.0}
    monkeypatch.setattr(rate_limit, "_now", lambda: clock["now"])
    backend = MemoryRateLimitBackend()

    assert asyncio.run(backend.hit("k", 60)) == 1
    assert asyncio.run(backend.hit("k", 60)) == 2

    clock["now"] += 60  # next window
    assert asyncio.run(backend.hit("k", 60)) == 1


def test_enforce_raises_after_the_limit_with_a_retry_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rate_limit, "_now", lambda: 1_000_000.0)

    for _ in range(3):
        asyncio.run(enforce_rate_limit("login:test", 3, 900))

    with pytest.raises(RateLimitedError) as excinfo:
        asyncio.run(enforce_rate_limit("login:test", 3, 900))

    assert excinfo.value.status_code == 429
    assert 1 <= excinfo.value.retry_after <= 900


def test_keys_are_counted_separately() -> None:
    for _ in range(2):
        asyncio.run(enforce_rate_limit("login:ip:a", 2, 900))

    asyncio.run(enforce_rate_limit("login:ip:b", 2, 900))  # a different key still has room


def test_an_unavailable_store_allows_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    class BrokenBackend:
        async def hit(self, key: str, window_seconds: int) -> int:
            raise ConnectionError("redis is down")

    monkeypatch.setattr(rate_limit, "_backend", BrokenBackend())

    asyncio.run(enforce_rate_limit("login:test", 1, 900))  # no exception: availability is kept


@requires_database
def test_sign_in_is_limited_per_email(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings().model_copy(
        update={"login_max_attempts_per_email": 3, "login_max_attempts_per_ip": 100}
    )
    monkeypatch.setattr("app.modules.auth.router.get_settings", lambda: settings)
    body = {"email": "nobody@example.com", "password": "wrong-password"}

    for _ in range(3):
        assert client.post("/api/auth/login", json=body).status_code == 401

    response = client.post("/api/auth/login", json=body)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"
    assert int(response.headers["Retry-After"]) >= 1


@requires_database
def test_sign_in_is_limited_per_ip_across_emails(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings().model_copy(
        update={"login_max_attempts_per_email": 100, "login_max_attempts_per_ip": 2}
    )
    monkeypatch.setattr("app.modules.auth.router.get_settings", lambda: settings)

    for index in range(2):
        response = client.post(
            "/api/auth/login",
            json={"email": f"user{index}@example.com", "password": "wrong-password"},
        )
        assert response.status_code == 401

    response = client.post(
        "/api/auth/login",
        json={"email": "another@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 429
