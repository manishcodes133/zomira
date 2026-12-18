from http import HTTPStatus

from app.core.exceptions import AppError


class InvalidStatusTransitionError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "invalid_status_transition"

    def __init__(self, current: str, action: str) -> None:
        super().__init__(f"Cannot {action.replace('_', ' ')} a restaurant that is {current.replace('_', ' ')}.")


class RestaurantIncompleteError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "restaurant_incomplete"

    def __init__(self, missing: list[str]) -> None:
        super().__init__(
            "Complete these details before submitting for review.",
            details={"missing": missing},
        )


class RestaurantNotApprovedError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "restaurant_not_approved"

    def __init__(self) -> None:
        super().__init__("Only approved restaurants can accept orders.")


class InvalidReferenceError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_reference"

    def __init__(self, entity: str) -> None:
        super().__init__(f"One or more selected {entity} are unknown or inactive.")
