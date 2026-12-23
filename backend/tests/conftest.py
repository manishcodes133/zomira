import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from tests.helpers import TEST_DATABASE_URL, sync_database_url

# Integration tests need a dedicated PostgreSQL database that is truncated between tests.
# Set TEST_DATABASE_URL to it (never the development database).
# Configuration must be in place before app modules are imported (settings are cached on first use).
if TEST_DATABASE_URL:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test:test@localhost:5432/test")
# Test-only signing key. Always forced so tests never use a real secret.
os.environ["JWT_SECRET_KEY"] = "test-only-signing-key-0123456789-abcdefghijklmnop"


@pytest.fixture
def db_reset() -> None:
    """Empties user-related tables. Seeded roles and permissions are kept."""
    from app.core.rate_limit import reset_rate_limits

    reset_rate_limits()
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to run database-backed tests")
    with psycopg.connect(sync_database_url(), autocommit=True) as conn:
        conn.execute(
            "TRUNCATE users, refresh_tokens, user_roles, restaurants, restaurant_staff, "
            "restaurant_categories, cuisines, audit_logs, food_categories, menu_items, inventory, favourites, user_addresses, carts, coupons, "
            "orders, order_items, order_status_history, payments, payment_webhook_events, refunds, "
            "delivery_partners, deliveries, delivery_offers, delivery_status_history, delivery_locations, notifications, platform_settings, restaurant_commissions CASCADE"
        )


@pytest.fixture
def client(db_reset: None) -> TestClient:
    from app.main import app

    # https base URL so Secure cookies are stored and sent, as they would be in production.
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
