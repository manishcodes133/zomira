# Authentication and Authorization

Status: **implemented in Phase 02.**

## Session model

Sessions use two HttpOnly cookies plus a CSRF token. No tokens are stored in `localStorage`.

| Cookie | Contents | Lifetime | Path | Readable by JS |
| --- | --- | --- | --- | --- |
| `zomira_access` | Signed JWT (HS256), claims: `sub`, `typ=access`, `iss=zomira`, `iat`, `exp` | 15 minutes | `/api` | No |
| `zomira_refresh` | Opaque random token (64 chars). Only its SHA-256 hash is stored. | 30 days | `/api/auth` | No |
| `zomira_csrf` | Random token used for double-submit CSRF checks | Same as refresh | `/` | **Yes** (by design) |

All cookies are `Secure` (unless `AUTH_COOKIE_SECURE=false`) and `SameSite=Lax`. Modern browsers accept `Secure` cookies on `http://localhost`.

## Flows

**Register** (`POST /api/auth/register`): validates input, rejects a duplicate email (case-insensitive), hashes the password with Argon2id, assigns the `customer` role, and sets all three cookies.

**Login** (`POST /api/auth/login`):
1. Looks up the email and row-locks the user (`SELECT … FOR UPDATE`) so concurrent attempts count correctly.
2. If the email is unknown, verifies against a dummy hash so timing does not reveal whether the account exists. The error is identical either way (`invalid_credentials`).
3. Returns `account_locked` (423) while a lock is active. Locks are checked before the password, so a locked account cannot be brute-forced.
4. After 5 consecutive failures, locks the account for 15 minutes.
5. A suspended account (`is_active = false`) gets `account_suspended` (403). This is revealed only after the password is correct.
6. On success, resets the failure counter, records `last_login_at`, rehashes the password if Argon2 parameters have changed, and sets cookies.

**Refresh** (`POST /api/auth/refresh`): rotates the refresh token. Each token is single-use and belongs to a *family* that started at login.
- Valid token: the old one is revoked and a new one in the same family is issued, along with a new access token.
- Reuse of a rotated token **after a 10-second grace window** is treated as theft: the whole family is revoked and the user must sign in again.
- Reuse **within** the 10-second window (for example, two tabs refreshing at the same moment) is rejected without revoking the family.
- Expired, unknown, or revoked tokens return `session_invalid` (401).

**Logout** (`POST /api/auth/logout`): revokes the refresh-token family and clears all three cookies. Works even if the session has already expired.

**Silent refresh (frontend):** when an API call returns 401, the client calls `/api/auth/refresh` once (concurrent calls share one request) and retries the original call. If the refresh fails, the user is treated as signed out.

## Authorization

Authorization is enforced on the backend. The frontend's role and permission data is for UI only.

- `get_current_user` reads the access cookie, validates it, and loads the user with roles and permissions on **every request**. Suspending a user or changing permissions therefore takes effect immediately, not when the token expires.
- `require_permissions("code", ...)` is a FastAPI dependency. It returns 403 `forbidden` unless the user holds every listed permission.
- Roles and permissions live in the database (`roles`, `permissions`, `role_permissions`, `user_roles`). Codes are defined in `app/core/permissions.py`.

### Seeded roles

| Role | Permissions |
| --- | --- |
| `customer` | `profile:read`, `profile:update` |
| `restaurant_owner` | `profile:read`, `profile:update` (restaurant permissions added in Phase 03) |
| `delivery_partner` | `profile:read`, `profile:update`, `delivery:work`. Granted by an administrator when the application is approved, and removed on rejection or suspension. |
| `super_admin` | All permissions, including the platform codes: `admin:dashboard:view`, `admin:users:manage`, `admin:orders:view`, `admin:payments:view`, `admin:coupons:manage`, `admin:commissions:manage`, `admin:audit:view` |

Only `customer` is assigned automatically. Other roles are granted by the phases that need them.

## CSRF protection

Cookie-authenticated requests must be protected against cross-site request forgery. The backend uses the double-submit pattern:

- Any request that carries a session cookie (`zomira_access` or `zomira_refresh`) and uses a state-changing method (POST, PUT, PATCH, DELETE) must send an `X-CSRF-Token` header.
- The header must exactly match the `zomira_csrf` cookie (compared in constant time). Otherwise the request fails with 403 `csrf_failed`.
- The frontend Axios client adds the header automatically.
- Login and register are not checked. They run before a session exists, and their cross-site impact is limited to creating or signing into an account.

## Password policy

- Minimum 10 characters, maximum 128. No composition rules, following NIST SP 800-63B guidance.
- Hashed with Argon2id (library defaults). The hash is never returned by any endpoint.

## Operational commands

Create the first platform administrator (prompts for the password, so it stays out of shell history):

```bash
# Docker Compose
docker compose exec -it backend python -m app.cli create-super-admin --email ops@example.com --full-name "Ops Admin"

# Native
cd backend && python -m app.cli create-super-admin --email ops@example.com --full-name "Ops Admin"
```

## Not yet implemented

- Sign-in is rate limited per client IP and per email address (Phase 12). Registration and the other routes are not limited yet. Counts live in Redis when `REALTIME_BACKEND=redis` and in process memory otherwise. If Redis is unreachable, requests are allowed and the failure is logged.
- Password change, password reset by email, and email verification (planned with the SMTP integration in Phase 10).
- Multi-factor authentication and OTP sign-in (optional SMS provider, later phase).
- Session listing and per-device revocation.
