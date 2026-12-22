from http import HTTPStatus
from typing import Any

from app.core.exceptions import AppError


class CheckoutBlockedError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "checkout_blocked"

    def __init__(self, issues: list[dict[str, Any]]) -> None:
        super().__init__("Your order cannot be placed yet. Review the issues below.", details=issues)


class CashOnDeliveryUnavailableError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "cod_unavailable"


class OrderTransitionError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "invalid_transition"


class PaymentSignatureError(AppError):
    status_code = HTTPStatus.BAD_REQUEST
    code = "payment_signature_invalid"

    def __init__(self) -> None:
        super().__init__("The payment could not be verified. If money was debited, it will be refunded automatically.")


class PaymentNotCapturedError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "payment_not_captured"

    def __init__(self) -> None:
        super().__init__("The payment has not been completed yet.")


class PaymentWindowClosedError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "payment_window_closed"

    def __init__(self) -> None:
        super().__init__("The time to pay for this order has passed. Please place the order again.")


class PaymentMismatchError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "payment_mismatch"

    def __init__(self) -> None:
        super().__init__("The payment does not match this order.")


class WebhookSignatureError(AppError):
    status_code = HTTPStatus.BAD_REQUEST
    code = "invalid_webhook_signature"

    def __init__(self) -> None:
        super().__init__("Webhook signature is invalid.")


class WebhookRetryError(AppError):
    """The event refers to a record this server has not committed yet. Responding with 409 makes the gateway retry."""

    status_code = HTTPStatus.CONFLICT
    code = "webhook_retry"

    def __init__(self) -> None:
        super().__init__("Related record not ready. Retry later.")
