from http import HTTPStatus

from app.core.exceptions import AppError


class CouponInvalidError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "coupon_invalid"

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message, details={"reason": reason})
