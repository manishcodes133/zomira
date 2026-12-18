import asyncio
import os

import psycopg
import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

requires_database = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="Set TEST_DATABASE_URL to run database-backed tests",
)

TEST_PASSWORD = "correct-horse-battery"


def sync_database_url() -> str:
    assert TEST_DATABASE_URL is not None
    return TEST_DATABASE_URL.replace("postgresql+psycopg://", "postgresql://", 1)


def create_super_admin(email: str, password: str = TEST_PASSWORD) -> None:
    from app.cli import _create_super_admin

    # Runs in its own event loop, separate from the TestClient loop.
    exit_code = asyncio.run(_create_super_admin(email, "Ops Admin", password))
    assert exit_code == 0


def set_user_active(email: str, active: bool) -> None:
    with psycopg.connect(sync_database_url(), autocommit=True) as conn:
        conn.execute("UPDATE users SET is_active = %s WHERE email = %s", (active, email))
