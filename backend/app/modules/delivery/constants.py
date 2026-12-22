from enum import StrEnum


class PartnerStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class Availability(StrEnum):
    OFFLINE = "offline"
    ONLINE = "online"


class VehicleType(StrEnum):
    BICYCLE = "bicycle"
    SCOOTER = "scooter"
    MOTORCYCLE = "motorcycle"
    CAR = "car"


class DeliveryStatus(StrEnum):
    SEARCHING = "searching"  # waiting for a partner; no offer is open
    OFFERED = "offered"  # one partner has an open offer
    ASSIGNED = "assigned"  # a partner accepted; not yet collected
    PICKED_UP = "picked_up"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    ASSIGNMENT_FAILED = "assignment_failed"  # every allowed offer was declined or timed out


class OfferStatus(StrEnum):
    OFFERED = "offered"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"  # the partner did not answer in time
    RELEASED = "released"  # the partner accepted, then cancelled before pickup


class DeliveryActor(StrEnum):
    SYSTEM = "system"
    PARTNER = "partner"
    ADMIN = "admin"


# Deliveries a partner is carrying. These count against their capacity.
ACTIVE_DELIVERY_STATUSES = frozenset(
    {DeliveryStatus.ASSIGNED.value, DeliveryStatus.PICKED_UP.value, DeliveryStatus.OUT_FOR_DELIVERY.value}
)
# Deliveries that still need a partner or a status update, shown to the customer and restaurant as "in progress".
OPEN_DELIVERY_STATUSES = ACTIVE_DELIVERY_STATUSES | {DeliveryStatus.SEARCHING.value, DeliveryStatus.OFFERED.value}
