from http import HTTPStatus

from app.core.exceptions import AppError


class ImageTooLargeError(AppError):
    status_code = HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    code = "image_too_large"

    def __init__(self, max_mb: int) -> None:
        super().__init__(f"Images must be {max_mb} MB or smaller.")


class UnsupportedImageError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "unsupported_image"

    def __init__(self) -> None:
        super().__init__("Upload a JPEG, PNG or WebP image.")


class CategoryNotEmptyError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "category_not_empty"

    def __init__(self) -> None:
        super().__init__("Move or delete the items in this category before deleting it.")


class MenuNameTakenError(AppError):
    status_code = HTTPStatus.CONFLICT
    code = "menu_name_taken"

    def __init__(self, entity: str) -> None:
        super().__init__(f"A {entity} with this name already exists.")


class InvalidAddonRuleError(AppError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_addon_rule"

    def __init__(self) -> None:
        super().__init__("The minimum selections cannot exceed the maximum, and the maximum must be at least 1.")
