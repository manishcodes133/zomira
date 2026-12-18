from http import HTTPStatus

from app.core.exceptions import AppError


class InvalidCredentialsError(AppError):
    # Same message for unknown email and wrong password, so accounts cannot be enumerated at login.
    status_code = HTTPStatus.UNAUTHORIZED
    code = "invalid_credentials"

    def __init__(self) -> None:
        super().__init__("Invalid email or password.")


class AccountLockedError(AppError):
    status_code = HTTPStatus.LOCKED
    code = "account_locked"

    def __init__(self) -> None:
        super().__init__("Too many failed sign-in attempts. Please try again in 15 minutes.")


class AccountSuspendedError(AppError):
    status_code = HTTPStatus.FORBIDDEN
    code = "account_suspended"

    def __init__(self) -> None:
        super().__init__("This account has been suspended. Contact ZOMIRA support.")


class SessionInvalidError(AppError):
    status_code = HTTPStatus.UNAUTHORIZED
    code = "session_invalid"

    def __init__(self) -> None:
        super().__init__("Your session has ended. Please sign in again.")


class EmailTakenError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "email_taken"

    def __init__(self) -> None:
        super().__init__("An account with this email already exists.")
