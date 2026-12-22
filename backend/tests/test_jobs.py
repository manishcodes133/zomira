"""Background jobs: closing unpaid orders and sending emails. The jobs run on the TestClient's event loop, the same
loop the database engine uses in these tests."""

from datetime import timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.integrations.email.base import EmailMessage
from app.jobs import runner
from tests.commerce_helpers import CUSTOMER, OWNER
from tests.helpers import requires_database, sync_database_url
from tests.test_discovery import MONDAY_1PM, catalog, pinned_clock  # noqa: F401  (fixtures)
from tests.test_orders import FakeRazorpay, clock, env, gateway, online_payments, order_detail, place, start  # noqa: F401
from tests.test_restaurants import csrf, sign_in

pytestmark = requires_database


class RecordingSender:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[EmailMessage] = []
        self.fail = fail

    async def send(self, message: EmailMessage) -> None:
        if self.fail:
            raise RuntimeError("smtp unavailable")
        self.sent.append(message)


def db_value(sql: str, *params: object) -> object:
    with psycopg.connect(sync_database_url(), autocommit=True) as conn:
        row = conn.execute(sql, params).fetchone()
    assert row is not None
    return row[0]


def run_jobs(client: TestClient, moment) -> dict[str, int]:  # type: ignore[no-untyped-def]
    return client.portal.call(runner.run_once, moment)  # type: ignore[union-attr]


def test_the_worker_closes_an_unpaid_online_order_when_its_window_passes(
    client: TestClient, catalog: tuple[str, str], gateway: FakeRazorpay, online_payments: None, clock: dict  # type: ignore[type-arg]  # noqa: F811
) -> None:
    _, address = start(client, catalog)
    order_id = place(client, address, method="razorpay", request_id="job-expire").json()["order"]["id"]
    assert db_value("SELECT status FROM orders WHERE id = %s", order_id) == "pending_payment"

    report = run_jobs(client, MONDAY_1PM + timedelta(minutes=30))
    assert report["expire_orders"] == 1
    assert db_value("SELECT status FROM orders WHERE id = %s", order_id) == "payment_failed"
    assert db_value("SELECT payment_status FROM orders WHERE id = %s", order_id) == "not_paid"


def test_important_updates_are_emailed_once(
    client: TestClient, catalog: tuple[str, str], monkeypatch: pytest.MonkeyPatch  # noqa: F811
) -> None:
    sender = RecordingSender()
    monkeypatch.setattr(runner, "get_email_sender", lambda: sender)
    shop, address = start(client, catalog)
    order_id = place(client, address, request_id="job-email").json()["order"]["id"]
    sign_in(client, CUSTOMER)
    client.post(f"/api/orders/{order_id}/cancel", json={"reason": "Changed my mind"}, headers=csrf(client))

    run_jobs(client, MONDAY_1PM)
    assert len(sender.sent) == 1
    assert sender.sent[0].subject == "Order cancelled"
    assert sender.sent[0].to == CUSTOMER
    assert "Changed my mind" not in sender.sent[0].body

    run_jobs(client, MONDAY_1PM + timedelta(minutes=1))
    assert len(sender.sent) == 1  # sent once, never repeated


def test_a_failed_email_is_retried_and_then_given_up(
    client: TestClient, catalog: tuple[str, str], monkeypatch: pytest.MonkeyPatch  # noqa: F811
) -> None:
    failing = RecordingSender(fail=True)
    monkeypatch.setattr(runner, "get_email_sender", lambda: failing)
    shop, address = start(client, catalog)
    order_id = place(client, address, request_id="job-retry").json()["order"]["id"]
    sign_in(client, CUSTOMER)
    client.post(f"/api/orders/{order_id}/cancel", json={}, headers=csrf(client))

    run_jobs(client, MONDAY_1PM)
    run_jobs(client, MONDAY_1PM)
    attempts = db_value("SELECT email_attempts FROM notifications WHERE kind = 'order.cancelled'")
    assert attempts == 2
    assert db_value("SELECT email_sent_at FROM notifications WHERE kind = 'order.cancelled'") is None


def test_the_expiry_job_is_a_no_op_when_nothing_is_due(client: TestClient) -> None:
    report = run_jobs(client, MONDAY_1PM)
    assert report == {"expire_orders": 0, "move_stale_offers": 0, "send_emails": 0}


__all__ = ["OWNER"]
