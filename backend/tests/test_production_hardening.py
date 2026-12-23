import asyncio
import json
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.core.middleware import request_id_var
from app.main import app

PRODUCTION_VALUES: dict[str, object] = {
    "app_env": "production",
    "database_url": "postgresql+psycopg://zomira:secret@db:5432/zomira",
    "jwt_secret_key": "prod-7f3a9c1e5b2d8f04a6e9c3b1d7f5a2e8c4b6d9f1",
    "auth_cookie_secure": True,
    "cors_origins": ["https://app.zomira.example"],
    "realtime_backend": "redis",
    "redis_url": "redis://redis:6379/0",
    "email_backend": "smtp",
    "smtp_host": "smtp.example.com",
    "storage_backend": "s3",
    "s3_bucket": "zomira-media",
    "log_format": "json",
}


def _production_settings(**overrides: object) -> Settings:
    values = {**PRODUCTION_VALUES, **overrides}
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_production_accepts_a_complete_configuration() -> None:
    settings = _production_settings()

    assert settings.app_env == "production"


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"auth_cookie_secure": False}, "AUTH_COOKIE_SECURE"),
        ({"jwt_secret_key": "change-me-local-only-generate-a-real-secret-value-here"}, "placeholder"),
        ({"cors_origins": ["http://localhost:5173"]}, "CORS_ORIGINS"),
        ({"realtime_backend": "memory"}, "REALTIME_BACKEND"),
        ({"email_backend": "log"}, "EMAIL_BACKEND"),
        ({"storage_backend": "local"}, "STORAGE_BACKEND"),
        ({"log_format": "text"}, "LOG_FORMAT"),
    ],
)
def test_production_refuses_development_settings(override: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        _production_settings(**override)


def test_development_keeps_development_defaults() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://zomira:secret@localhost:5432/zomira",
        jwt_secret_key="local-dev-secret-0123456789abcdefghijklmnop",
    )

    assert settings.app_env == "local"
    assert settings.storage_backend == "local"


def test_response_carries_a_generated_request_id_and_security_headers() -> None:
    response = TestClient(app).get("/api/health")

    assert response.status_code == 200
    assert len(response.headers["X-Request-ID"]) == 32
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_a_safe_incoming_request_id_is_kept() -> None:
    response = TestClient(app).get("/api/health", headers={"X-Request-ID": "trace-2026.12.23_abc"})

    assert response.headers["X-Request-ID"] == "trace-2026.12.23_abc"


def test_an_unsafe_incoming_request_id_is_replaced() -> None:
    response = TestClient(app).get("/api/health", headers={"X-Request-ID": "bad id with spaces"})

    assert response.headers["X-Request-ID"] != "bad id with spaces"
    assert len(response.headers["X-Request-ID"]) == 32


def test_json_log_lines_include_the_request_id() -> None:
    record = logging.LogRecord("app.test", logging.WARNING, __file__, 1, "something happened", None, None)
    token = request_id_var.set("req-123")
    try:
        line = JsonFormatter().format(record)
    finally:
        request_id_var.reset(token)

    payload = json.loads(line)
    assert payload["level"] == "WARNING"
    assert payload["message"] == "something happened"
    assert payload["request_id"] == "req-123"


def test_redis_readiness_check_reports_an_unreachable_server() -> None:
    from app.api.health import _check_redis

    # Port 1 on localhost is closed, so the ping fails quickly.
    assert asyncio.run(_check_redis("redis://127.0.0.1:1/0")) == "error"
