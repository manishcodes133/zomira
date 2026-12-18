import secrets
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

import jwt
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.cookies import ACCESS_COOKIE, CSRF_COOKIE, CSRF_HEADER, REFRESH_COOKIE
from app.core.database import get_db_session
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})

DbSession = Annotated[AsyncSession, Depends(get_db_session)]


async def verify_csrf(request: Request) -> None:
    """Double-submit CSRF check.

    Applies only to requests that carry session cookies, since those are the ones a cross-site
    attacker could ride. A state-changing request must echo the csrf cookie in the X-CSRF-Token header.
    """
    if request.method in SAFE_METHODS:
        return
    has_session = ACCESS_COOKIE in request.cookies or REFRESH_COOKIE in request.cookies
    if not has_session:
        return

    cookie_value = request.cookies.get(CSRF_COOKIE)
    header_value = request.headers.get(CSRF_HEADER)
    if not cookie_value or not header_value or not secrets.compare_digest(cookie_value, header_value):
        raise ForbiddenError("CSRF validation failed.", code="csrf_failed")


async def get_current_user(request: Request, session: DbSession) -> User:
    """Resolves the signed-in user from the access cookie. Re-reads the user on every request, so suspension
    and permission changes take effect immediately rather than when the token expires."""
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise UnauthorizedError("Authentication required.")
    try:
        user_id = decode_access_token(token)
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Your session has expired. Please sign in again.", code="token_expired") from exc

    user = await UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Authentication required.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_optional_user(request: Request, session: DbSession) -> User | None:
    """The signed-in user, or None for visitors. Public pages use this only for personal flags such as favourites."""
    try:
        return await get_current_user(request, session)
    except (UnauthorizedError, ForbiddenError):
        return None


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_permissions(*codes: str) -> Callable[..., Coroutine[Any, Any, User]]:
    """Dependency factory: the caller must hold every listed permission. Enforced server-side only."""
    required = frozenset(codes)

    async def dependency(user: CurrentUser) -> User:
        if not required <= user.permission_codes:
            raise ForbiddenError("You do not have permission to perform this action.")
        return user

    return dependency
