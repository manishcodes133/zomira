import secrets

from fastapi import Response

from app.core.config import get_settings
from app.modules.auth.service import IssuedSession

ACCESS_COOKIE = "zomira_access"
REFRESH_COOKIE = "zomira_refresh"
# Readable by JavaScript on purpose: the client echoes it in X-CSRF-Token (double-submit pattern).
CSRF_COOKIE = "zomira_csrf"
CSRF_HEADER = "X-CSRF-Token"

# Access cookie goes to the whole API. Refresh cookie goes only to /api/auth, so it is never sent on ordinary calls.
ACCESS_COOKIE_PATH = "/api"
REFRESH_COOKIE_PATH = "/api/auth"
CSRF_COOKIE_PATH = "/"


def set_session_cookies(response: Response, session: IssuedSession) -> None:
    settings = get_settings()
    secure = settings.auth_cookie_secure
    csrf_token = secrets.token_urlsafe(32)

    response.set_cookie(
        ACCESS_COOKIE,
        session.access_token,
        max_age=session.access_expires_in,
        path=ACCESS_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite="lax",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        session.refresh_token,
        max_age=session.refresh_expires_in,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite="lax",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        max_age=session.refresh_expires_in,
        path=CSRF_COOKIE_PATH,
        httponly=False,
        secure=secure,
        samesite="lax",
    )


def clear_session_cookies(response: Response) -> None:
    secure = get_settings().auth_cookie_secure
    response.delete_cookie(ACCESS_COOKIE, path=ACCESS_COOKIE_PATH, secure=secure, httponly=True, samesite="lax")
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH, secure=secure, httponly=True, samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path=CSRF_COOKIE_PATH, secure=secure, httponly=False, samesite="lax")
