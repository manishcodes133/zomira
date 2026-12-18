import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import RoleName
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.modules.auth.errors import (
    AccountLockedError,
    AccountSuspendedError,
    EmailTakenError,
    InvalidCredentialsError,
    SessionInvalidError,
)
from app.modules.auth.models import RefreshToken
from app.modules.auth.repository import RefreshTokenRepository, RoleRepository
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.shared.time import utc_now

MAX_FAILED_LOGIN_ATTEMPTS = 5
ACCOUNT_LOCK_DURATION = timedelta(minutes=15)
# A rotated refresh token re-presented within this window is treated as a benign race
# (e.g. two tabs refreshing at once) and rejected without revoking the family.
REFRESH_REUSE_GRACE = timedelta(seconds=10)

# Hash of a random password. Verifying against it when the email is unknown keeps response timing
# the same whether or not the account exists.
_DUMMY_PASSWORD_HASH = hash_password(generate_opaque_token())


@dataclass(frozen=True)
class IssuedSession:
    user: User
    access_token: str
    access_expires_in: int
    refresh_token: str
    refresh_expires_in: int


class AuthService:
    """Registration, sign-in, refresh-token rotation and sign-out.

    Methods commit their own transactions. Callers must not commit separately.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._roles = RoleRepository(session)
        self._tokens = RefreshTokenRepository(session)

    async def register(self, *, email: str, password: str, full_name: str, user_agent: str | None) -> IssuedSession:
        normalized_email = email.lower()
        if await self._users.email_exists(normalized_email):
            raise EmailTakenError()

        customer_role = await self._roles.get_by_name(RoleName.CUSTOMER)
        if customer_role is None:
            # Seeded by migration. Missing means the database was not migrated.
            raise RuntimeError("Role 'customer' is missing. Run `alembic upgrade head`.")

        user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            full_name=full_name,
            is_active=True,
            failed_login_attempts=0,
        )
        user.roles = [customer_role]
        self._users.add(user)
        await self._session.flush()

        loaded = await self._users.get_by_id(user.id)
        assert loaded is not None
        issued = self._issue_session(loaded, user_agent)
        await self._session.commit()
        return issued

    async def login(self, *, email: str, password: str, user_agent: str | None) -> IssuedSession:
        normalized_email = email.lower()
        user = await self._users.get_by_email_for_update(normalized_email)

        if user is None:
            verify_password(_DUMMY_PASSWORD_HASH, password)  # equalise timing
            raise InvalidCredentialsError()

        now = utc_now()
        if user.locked_until is not None and user.locked_until > now:
            raise AccountLockedError()

        if not verify_password(user.password_hash, password):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
                user.locked_until = now + ACCOUNT_LOCK_DURATION
                user.failed_login_attempts = 0
            await self._session.commit()
            raise InvalidCredentialsError()

        # Correct password. Reveal suspension only now, so it cannot be probed without the password.
        if not user.is_active:
            raise AccountSuspendedError()

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        issued = self._issue_session(user, user_agent)
        await self._session.commit()
        return issued

    async def refresh(self, *, refresh_token: str, user_agent: str | None) -> IssuedSession:
        now = utc_now()
        stored = await self._tokens.get_by_hash(hash_opaque_token(refresh_token), lock=True)
        if stored is None:
            raise SessionInvalidError()

        if stored.revoked_at is not None:
            if now - stored.revoked_at > REFRESH_REUSE_GRACE:
                # A rotated token came back after the grace window: assume theft and end the whole session chain.
                await self._tokens.revoke_family(stored.family_id, now)
                await self._session.commit()
            raise SessionInvalidError()

        if stored.expires_at <= now:
            raise SessionInvalidError()

        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise SessionInvalidError()

        stored.revoked_at = now  # rotate: this token can never be used again
        issued = self._issue_session(user, user_agent, family_id=stored.family_id)
        await self._session.commit()
        return issued

    async def logout(self, *, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        stored = await self._tokens.get_by_hash(hash_opaque_token(refresh_token), lock=True)
        if stored is not None and stored.revoked_at is None:
            await self._tokens.revoke_family(stored.family_id, utc_now())
        await self._session.commit()

    def _issue_session(
        self,
        user: User,
        user_agent: str | None,
        *,
        family_id: uuid.UUID | None = None,
    ) -> IssuedSession:
        settings = get_settings()
        now = utc_now()
        raw_refresh = generate_opaque_token()
        refresh_lifetime = timedelta(days=settings.refresh_token_ttl_days)

        self._tokens.add(
            RefreshToken(
                user_id=user.id,
                family_id=family_id or uuid.uuid4(),
                token_hash=hash_opaque_token(raw_refresh),
                user_agent=user_agent[:255] if user_agent else None,
                created_at=now,
                expires_at=now + refresh_lifetime,
            )
        )
        access_token, access_ttl = create_access_token(user.id)
        return IssuedSession(
            user=user,
            access_token=access_token,
            access_expires_in=access_ttl,
            refresh_token=raw_refresh,
            refresh_expires_in=int(refresh_lifetime.total_seconds()),
        )
