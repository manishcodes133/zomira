from fastapi import APIRouter, Cookie, Request, Response, status

from app.api.cookies import REFRESH_COOKIE, clear_session_cookies, set_session_cookies
from app.api.deps import DbSession
from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.core.rate_limit import enforce_rate_limit
from app.modules.auth.schemas import LoginRequest, RegisterRequest
from app.modules.auth.service import AuthService, IssuedSession
from app.modules.users.schemas import UserProfile

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserProfile, summary="Create an account")
async def register(body: RegisterRequest, request: Request, session: DbSession) -> Response:
    issued: IssuedSession = await AuthService(session).register(
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        user_agent=_user_agent(request),
    )
    return _session_response(issued, status.HTTP_201_CREATED)


@router.post("/login", response_model=UserProfile, summary="Sign in with email and password")
async def login(body: LoginRequest, request: Request, session: DbSession) -> Response:
    # Checked before the password, so a guessing run stops early. Unknown emails count too, so the limit does not
    # reveal which accounts exist.
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    window = settings.login_rate_window_seconds
    await enforce_rate_limit(f"login:ip:{client_ip}", settings.login_max_attempts_per_ip, window)
    await enforce_rate_limit(f"login:email:{body.email.lower()}", settings.login_max_attempts_per_email, window)

    issued = await AuthService(session).login(
        email=body.email,
        password=body.password,
        user_agent=_user_agent(request),
    )
    return _session_response(issued, status.HTTP_200_OK)


@router.post(
    "/refresh",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Rotate the refresh token and issue a new access token",
)
async def refresh(
    request: Request,
    session: DbSession,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
) -> Response:
    if not refresh_token:
        raise UnauthorizedError("Authentication required.")
    issued = await AuthService(session).refresh(refresh_token=refresh_token, user_agent=_user_agent(request))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    set_session_cookies(response, issued)
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="End the current session")
async def logout(
    session: DbSession,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
) -> Response:
    await AuthService(session).logout(refresh_token=refresh_token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookies(response)
    return response


def _session_response(issued: IssuedSession, status_code: int) -> Response:
    body = UserProfile.from_user(issued.user).model_dump_json()
    response = Response(content=body, status_code=status_code, media_type="application/json")
    set_session_cookies(response, issued)
    return response
