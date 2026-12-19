from http import HTTPStatus

from app.core.exceptions import AppError


class CartRestaurantConflictError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "cart_restaurant_conflict"

    def __init__(self, current_restaurant: str) -> None:
        super().__init__(
            f"Your cart has dishes from {current_restaurant}. Clear it before adding dishes from another restaurant.",
            details={"current_restaurant": current_restaurant},
        )


class ItemUnavailableError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "item_unavailable"


class InvalidOptionsError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_options"


class QuantityLimitError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "quantity_limit"

    def __init__(self, maximum: int) -> None:
        super().__init__(f"You can order up to {maximum} of the same dish in one line.")


class CartFullError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "cart_full"

    def __init__(self, maximum: int) -> None:
        super().__init__(f"A cart can hold up to {maximum} different dishes.")


class CartEmptyError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "cart_empty"

    def __init__(self) -> None:
        super().__init__("Your cart is empty.")
