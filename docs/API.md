# API Reference

Base path: `/api`. All responses are JSON. Interactive docs (non-production): `/api/docs`.

This document covers implemented endpoints only. It grows with each phase.

## Conventions

### Authentication

Authenticated endpoints read the session from the `zomira_access` HttpOnly cookie. No `Authorization` header is needed. See [AUTHENTICATION.md](AUTHENTICATION.md).

### CSRF

State-changing requests (POST, PUT, PATCH, DELETE) that carry session cookies must send the `X-CSRF-Token` header, set to the value of the `zomira_csrf` cookie. The frontend client does this automatically.

### Errors

Every error uses one envelope:

```json
{
  "error": {
    "code": "invalid_credentials",
    "message": "Invalid email or password.",
    "details": null
  }
}
```

`details` appears only when the error carries extra information, such as validation errors (422):

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": [{ "loc": ["body", "password"], "msg": "String should have at least 10 characters", "type": "string_too_short" }]
  }
}
```

Unexpected failures return `500` with code `internal_error` and a generic message. Details are written to the server log only.

### Error codes

| HTTP | `code` | Meaning |
| --- | --- | --- |
| 401 | `not_authenticated` | No valid session cookie |
| 401 | `token_expired` | Access token expired. The client should refresh and retry. |
| 401 | `invalid_credentials` | Wrong email or password |
| 401 | `session_invalid` | Refresh token unknown, expired, or revoked |
| 403 | `forbidden` | Authenticated but missing a required permission |
| 403 | `csrf_failed` | Missing or mismatched `X-CSRF-Token` |
| 403 | `account_suspended` | Correct password, but the account is suspended |
| 409 | `email_taken` | Registration with an existing email |
| 423 | `account_locked` | Too many failed sign-ins. Locked for 15 minutes. |
| 422 | `validation_error` | Request body failed validation |
| 404 | `not_found` | Unknown route or resource |
| 405 | `method_not_allowed` | Wrong HTTP method for the route |
| 404 | `not_found` | Also returned for restaurants the caller cannot see, so existence is not leaked |
| 409 | `invalid_status_transition` | Restaurant status does not allow the action (for example, suspending a draft) |
| 409 | `restaurant_not_approved` | Action needs an approved restaurant (for example, toggling orders) |
| 409 | `catalog_name_taken` | Category or cuisine name or slug already exists |
| 409 | `already_owner` | Invite targets the restaurant's owner |
| 409 | `already_staff` | Invite targets someone already on the team |
| 422 | `restaurant_incomplete` | Submission blocked. `details.missing` lists what to fix. |
| 422 | `invalid_reference` | A category or cuisine id is unknown or inactive |

## Health

### `GET /api/health`

Liveness probe. Does not touch external services.

- `200` `{ "status": "ok" }`

### `GET /api/health/ready`

Readiness probe. Verifies that PostgreSQL answers `SELECT 1`.

- `200` `{ "status": "ok", "checks": { "database": "ok" } }`
- `503` `{ "status": "degraded", "checks": { "database": "error" } }`

## Authentication

### `POST /api/auth/register`

Creates a customer account and signs the user in.

Request:

```json
{ "email": "asha@example.com", "password": "at-least-10-chars", "full_name": "Asha Verma" }
```

- `201` user profile (see below). Sets `zomira_access`, `zomira_refresh` and `zomira_csrf` cookies.
- `409` `email_taken`
- `422` `validation_error` (password 10–128 characters, valid email, name 2–120 characters)

### `POST /api/auth/login`

Request: `{ "email": "...", "password": "..." }`

- `200` user profile. Sets session cookies.
- `401` `invalid_credentials`, `403` `account_suspended`, `423` `account_locked`

### `POST /api/auth/refresh`

Rotates the refresh token and issues a new access token. Reads the `zomira_refresh` cookie. Requires the CSRF header.

- `204` with new session cookies
- `401` `not_authenticated` (no cookie) or `session_invalid` (unknown, expired, or reused token)

### `POST /api/auth/logout`

Ends the session and clears cookies. Requires the CSRF header if session cookies are present. Idempotent.

- `204`

## Users

### User profile object

```json
{
  "id": "c59621c4-f442-4e77-9d3e-fb32a9277645",
  "email": "asha@example.com",
  "full_name": "Asha Verma",
  "phone": "+919876543210",
  "roles": ["customer"],
  "permissions": ["profile:read", "profile:update"],
  "created_at": "2026-12-18T09:49:15.117485Z"
}
```

`roles` and `permissions` describe what the server will allow. Use them for UI decisions only.

### `GET /api/users/me`

Returns the signed-in user's profile. Requires `profile:read`.

- `200` user profile
- `401` `not_authenticated`

### `PATCH /api/users/me`

Updates the signed-in user's profile. Requires `profile:update` and the CSRF header.

Request (all fields optional):

```json
{ "full_name": "Asha K. Verma", "phone": "+919876543210" }
```

- `phone` accepts 10–15 digits with an optional leading `+`. Send `null` to clear it. Omit it to leave it unchanged.
- Unknown fields are rejected (422), so `roles` or `is_active` cannot be set this way.
- `200` updated user profile
- `401`, `403` (`csrf_failed`), `422`

## Restaurants

Restaurant endpoints need `restaurant:create` (customers and owners hold it), `restaurant:view` or `restaurant:manage`, as listed per endpoint. Access inside a restaurant is decided by membership: owner, manager, staff, or platform reviewer (read-only). Anyone else gets `404`.

Writes need the CSRF header.

### Restaurant object

```json
{
  "id": "3f0c5a2e-6b1d-4c8e-9a51-0d2e7b9c4a10",
  "slug": "spice-route-a1b2c3",
  "name": "Spice Route",
  "description": "Coastal kitchen serving Malabar classics...",
  "phone": "+919876543210",
  "email": null,
  "address_line1": "12 MG Road",
  "address_line2": null,
  "city": "Bengaluru",
  "state": "Karnataka",
  "postal_code": "560001",
  "latitude": null,
  "longitude": null,
  "fssai_license_number": "12345678901234",
  "gst_number": null,
  "price_category": 2,
  "avg_prep_time_minutes": 30,
  "min_order_amount": "150.00",
  "currency": "INR",
  "status": "draft",
  "is_accepting_orders": false,
  "rejection_reason": null,
  "submitted_at": null,
  "reviewed_at": null,
  "categories": [{ "id": "...", "name": "Biryani", "slug": "biryani" }],
  "cuisines": [{ "id": "...", "name": "South Indian", "slug": "south-indian" }],
  "operating_hours": [{ "day_of_week": 0, "is_closed": false, "opens_at": "10:00:00", "closes_at": "22:00:00" }],
  "my_role": "owner"
}
```

- `status`: `draft`, `pending_approval`, `approved`, `rejected`, `suspended`.
- `my_role`: `owner`, `manager`, `staff`, or `admin` (platform reviewer, read-only).
- `day_of_week`: 0 = Monday through 6 = Sunday.
- `min_order_amount` is a decimal string in rupees.

### Lifecycle

| From | Action | To |
| --- | --- | --- |
| `draft`, `rejected` | submit | `pending_approval` |
| `pending_approval` | approve | `approved` |
| `pending_approval` | reject | `rejected` |
| `approved` | suspend | `suspended` |
| `suspended` | reactivate | `approved` |
| `approved` | legal change (name, address, FSSAI, GSTIN) | `pending_approval` |

### `POST /api/restaurants`

Registers a restaurant. Requires `restaurant:create`. Creates it as `draft` and makes the caller its owner.

Request: `name`, `phone`, `address_line1`, `city`, `state`, `postal_code` are required. Optional: `description`, `email`, `address_line2`, `fssai_license_number` (14 digits), `gst_number` (15 characters), `price_category` (1–4, default 2), `avg_prep_time_minutes` (5–180, default 30), `min_order_amount` (default `"0"`), `latitude` and `longitude` (must be sent together).

- `201` restaurant
- `422` `validation_error`

### `GET /api/restaurants/mine?limit=&offset=`

Restaurants the caller owns or works at. Requires `restaurant:view`.

- `200` `{ "items": [restaurant], "total": 1, "limit": 20, "offset": 0 }`. `limit` is 1–100 (default 20).

### `GET /api/restaurants/{id}`

- `200` restaurant. `404` if not visible to the caller.

### `PATCH /api/restaurants/{id}`

Partial update. Requires `restaurant:manage` and owner or manager membership. Required fields cannot be set to `null`. Changing a legal field on an approved restaurant moves it to `pending_approval`.

- `200` restaurant. `422` `validation_error`

### `POST /api/restaurants/{id}/submit`

Moves `draft` or `rejected` to `pending_approval`. Requires owner or manager.

- `200` restaurant
- `422` `restaurant_incomplete` with `details: { "missing": ["description (at least 20 characters)", "fssai_license_number", "categories", "cuisines", "operating_hours (all 7 days)"] }`
- `409` `invalid_status_transition`

### `PUT /api/restaurants/{id}/hours`

Replaces the whole week. Requires owner or manager. Send exactly seven entries, one per day, with unique `day_of_week`.

```json
{
  "days": [
    { "day_of_week": 0, "is_closed": false, "opens_at": "10:00", "closes_at": "22:00" },
    { "day_of_week": 1, "is_closed": true, "opens_at": null, "closes_at": null }
  ]
}
```

- `closes_at` must be after `opens_at`. Overnight hours are not supported yet. Closed days must not carry times.
- `200` restaurant. `422` `validation_error`

### `PUT /api/restaurants/{id}/categories` and `PUT /api/restaurants/{id}/cuisines`

Replace the selection. Body: `{ "ids": ["<uuid>", ...] }`. Unique, at most 20. Owner or manager.

- `200` restaurant. `422` `invalid_reference` if an id is unknown or inactive.

### `PATCH /api/restaurants/{id}/availability`

Turns order acceptance on or off. Requires owner or manager and an `approved` restaurant.

```json
{ "is_accepting_orders": true }
```

- `200` restaurant. `409` `restaurant_not_approved`

### Team

Team endpoints live under `/api/restaurants/{id}/staff`. Owners manage the team. Managers can view it. Only `manager` and `staff` can be granted; ownership is not transferable through these endpoints.

- `GET /staff`: list members. Owner, manager, or staff.
- `POST /staff`: `{ "email": "...", "role": "manager" | "staff" }` (default `staff`). Owner only. The person must already have a ZOMIRA account. `201` member. `404` if no account exists for that email. `409` `already_owner` or `already_staff`.
- `PATCH /staff/{user_id}`: `{ "role": "manager" | "staff" }`. Owner only. `200` member.
- `DELETE /staff/{user_id}`: owner only. `204`. If the person has no other restaurant, their `restaurant_staff` role is revoked.

Member object: `{ "user_id", "full_name", "email", "role" }`.

Invite responses reveal whether an email is registered (`404` vs `201`). This is an accepted trade-off, and every invite is audited.

## Catalog

Categories and cuisines are reference data.

- `GET /api/catalog/categories` and `GET /api/catalog/cuisines`: active items. Requires `profile:read`. Returns `[{ "id", "name", "slug", "is_active" }]`.
- `GET /api/admin/catalog/categories`, `GET /api/admin/catalog/cuisines`: all items, including inactive. Requires `admin:catalog:manage`.
- `POST /api/admin/catalog/{categories|cuisines}`: `{ "name": "..." }` (2–60 characters). `201`. `409` `catalog_name_taken`.
- `PATCH /api/admin/catalog/{categories|cuisines}/{id}`: `{ "name"?, "is_active"? }`. Changes are audited.

## Platform review

All routes require `admin:restaurants:review`.

- `GET /api/admin/restaurants?status=pending_approval&limit=&offset=`: review queue, oldest submissions first. `status` is optional.
- `POST /api/admin/restaurants/{id}/approve`: `pending_approval` to `approved`.
- `POST /api/admin/restaurants/{id}/reject`: `{ "reason": "..." }` (5–500 characters). `pending_approval` to `rejected`. Also stops order acceptance.
- `POST /api/admin/restaurants/{id}/suspend`: `{ "reason": "..." }`. `approved` to `suspended`.
- `POST /api/admin/restaurants/{id}/reactivate`: `suspended` to `approved`.

Each action writes an `audit_logs` row in the same transaction. Invalid transitions return `409` `invalid_status_transition`.
