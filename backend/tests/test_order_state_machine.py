"""Pure lifecycle rules. No database: these run in every environment."""

import pytest

from app.modules.orders.constants import Actor, OrderStatus
from app.modules.orders.state_machine import InvalidTransitionError, allowed_targets, check_transition

S = OrderStatus
A = Actor


def test_the_happy_path_is_allowed_in_order() -> None:
    steps = [
        (S.PENDING_PAYMENT, S.PLACED, A.PAYMENT),
        (S.PLACED, S.CONFIRMED, A.RESTAURANT),
        (S.CONFIRMED, S.PREPARING, A.RESTAURANT),
        (S.PREPARING, S.READY_FOR_PICKUP, A.RESTAURANT),
        (S.READY_FOR_PICKUP, S.PICKED_UP, A.DELIVERY),
        (S.PICKED_UP, S.OUT_FOR_DELIVERY, A.DELIVERY),
        (S.OUT_FOR_DELIVERY, S.DELIVERED, A.DELIVERY),
    ]
    for current, target, actor in steps:
        check_transition(current, target, actor)


@pytest.mark.parametrize(
    ("current", "target", "actor"),
    [
        (S.PLACED, S.DELIVERED, A.DELIVERY),  # cannot skip the kitchen
        (S.PREPARING, S.CANCELLED, A.CUSTOMER),  # food has started
        (S.PLACED, S.CONFIRMED, A.CUSTOMER),  # only the restaurant accepts
        (S.PENDING_PAYMENT, S.PLACED, A.RESTAURANT),  # only the payment step places an unpaid order
        (S.PLACED, S.REFUNDED, A.PAYMENT),  # refunds go through REFUND_PENDING
        (S.DELIVERED, S.REFUND_PENDING, A.CUSTOMER),  # delivered orders are final
        (S.REFUNDED, S.PLACED, A.PAYMENT),
    ],
)
def test_forbidden_transitions_are_rejected(current: S, target: S, actor: A) -> None:
    with pytest.raises(InvalidTransitionError):
        check_transition(current, target, actor)


def test_restaurant_can_reject_a_placed_order_and_customer_can_cancel_it() -> None:
    assert allowed_targets(S.PLACED, A.RESTAURANT) == {S.CONFIRMED, S.REJECTED, S.REFUND_PENDING}
    assert allowed_targets(S.PLACED, A.CUSTOMER) == {S.CANCELLED, S.REFUND_PENDING}


def test_a_late_payment_on_a_closed_order_leads_to_a_refund() -> None:
    for closed in (S.PAYMENT_FAILED, S.CANCELLED, S.REJECTED):
        check_transition(closed, S.REFUND_PENDING, A.PAYMENT)
        check_transition(S.REFUND_PENDING, S.REFUNDED, A.PAYMENT)


def test_no_status_is_left_without_an_explicit_entry() -> None:
    """Every status is either a source of transitions or terminal, so no order can get stuck by accident."""
    terminal = {S.PAYMENT_FAILED, S.DELIVERED, S.REFUNDED}
    from app.modules.orders.state_machine import TRANSITIONS

    for status in OrderStatus:
        if status in terminal:
            continue
        assert TRANSITIONS.get(status), f"{status} has no outgoing transitions"
