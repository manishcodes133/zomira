from http import HTTPStatus

from app.core.exceptions import AppError, ConflictError, ForbiddenError


class PartnerNotApprovedError(ForbiddenError):
    code = "partner_not_approved"

    def __init__(self) -> None:
        super().__init__("Your delivery partner account is not approved for deliveries.")


class OfferClosedError(ConflictError):
    code = "offer_closed"

    def __init__(self) -> None:
        super().__init__("This offer is no longer open. It may have expired or been taken.")


class CapacityReachedError(ConflictError):
    code = "capacity_reached"

    def __init__(self, limit: int) -> None:
        super().__init__(f"You can hold at most {limit} open deliveries at a time.")


class DeliveryTransitionError(ConflictError):
    code = "invalid_delivery_transition"


class CashNotCollectedError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "cash_not_collected"

    def __init__(self) -> None:
        super().__init__("Collect the cash from the customer before marking this delivery as delivered.")
