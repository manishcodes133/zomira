from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.core.database import get_db_session
from app.main import app


def test_liveness_returns_ok_without_database() -> None:
    client = TestClient(app)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_ok_when_database_answers() -> None:
    session = AsyncMock()

    async def override() -> AsyncMock:
        return session

    app.dependency_overrides[get_db_session] = override
    try:
        response = TestClient(app).get("/api/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}


def test_readiness_returns_503_when_database_fails() -> None:
    session = AsyncMock()
    session.execute.side_effect = RuntimeError("connection refused")

    async def override() -> AsyncMock:
        return session

    app.dependency_overrides[get_db_session] = override
    try:
        response = TestClient(app).get("/api/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "checks": {"database": "error"}}


def test_unknown_route_uses_error_envelope() -> None:
    response = TestClient(app).get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert "message" in response.json()["error"]
