"""The order lifecycle as data. Pure: no database or request objects, so every rule is unit-tested directly.

Each allowed transition names the actors that may request it. A transition not listed here is rejected, even if a
client sends it, and the service layer turns that rejection into a 409.
"""

from collections.abc import Mapping

from app.modules.orders.constants import Actor, OrderStatus

S = OrderStatus
A = Actor

TRANSITIONS: Mapping[OrderStatus, Mapping[OrderStatus, frozenset[Actor]]] = {
    S.PENDING_PAYMENT: {
        S.PLACED: frozenset({A.PAYMENT}),
        S.PAYMENT_FAILED: frozenset({A.SYSTEM}),
        S.CANCELLED: frozenset({A.CUSTOMER}),
    },
    S.PLACED: {
        S.CONFIRMED: frozenset({A.RESTAURANT}),
        S.REJECTED: frozenset({A.RESTAURANT}),
        S.CANCELLED: frozenset({A.CUSTOMER}),
        S.REFUND_PENDING: frozenset({A.RESTAURANT, A.CUSTOMER}),
    },
    S.CONFIRMED: {S.PREPARING: frozenset({A.RESTAURANT})},
    S.PREPARING: {S.READY_FOR_PICKUP: frozenset({A.RESTAURANT})},
    S.READY_FOR_PICKUP: {S.PICKED_UP: frozenset({A.DELIVERY})},
    S.PICKED_UP: {S.OUT_FOR_DELIVERY: frozenset({A.DELIVERY})},
    S.OUT_FOR_DELIVERY: {S.DELIVERED: frozenset({A.DELIVERY})},
    # A payment that succeeds after the order was closed is refunded, because its stock has been released.
    S.PAYMENT_FAILED: {S.REFUND_PENDING: frozenset({A.PAYMENT})},
    S.CANCELLED: {S.REFUND_PENDING: frozenset({A.PAYMENT})},
    S.REJECTED: {S.REFUND_PENDING: frozenset({A.PAYMENT})},
    S.REFUND_PENDING: {S.REFUNDED: frozenset({A.PAYMENT})},
}


class InvalidTransitionError(Exception):
    def __init__(self, current: OrderStatus, target: OrderStatus) -> None:
        super().__init__(f"Cannot move an order from {current} to {target}.")
        self.current = current
        self.target = target


def allowed_targets(current: OrderStatus, actor: Actor) -> frozenset[OrderStatus]:
    return frozenset(target for target, actors in TRANSITIONS.get(current, {}).items() if actor in actors)


def check_transition(current: OrderStatus, target: OrderStatus, actor: Actor) -> None:
    """Raises InvalidTransitionError unless the actor may move the order from current to target."""
    actors = TRANSITIONS.get(current, {}).get(target)
    if actors is None or actor not in actors:
        raise InvalidTransitionError(current, target)
