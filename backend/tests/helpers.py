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


def insert_coupon(
    code: str,
    *,
    discount_type: str = "flat",
    value: str = "50",
    min_order_amount: str = "0",
    max_discount: str | None = None,
    restaurant_id: str | None = None,
    starts_at: str | None = None,
    ends_at: str | None = None,
    is_active: bool = True,
    usage_limit: int | None = None,
) -> None:
    """Coupons have no API until Phase 11, so tests create them directly in the test database."""
    with psycopg.connect(sync_database_url(), autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO coupons (id, code, description, discount_type, value, max_discount, min_order_amount,
                                 restaurant_id, starts_at, ends_at, is_active, usage_limit, redemption_count,
                                 created_at, updated_at)
            VALUES (gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0, now(), now())
            """,
            (
                code,
                f"Test coupon {code}",
                discount_type,
                value,
                max_discount,
                min_order_amount,
                restaurant_id,
                starts_at,
                ends_at,
                is_active,
                usage_limit,
            ),
        )
