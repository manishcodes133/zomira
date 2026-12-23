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
| 409 | `category_not_empty` | Menu category still has dishes. Move or delete them first. |
| 409 | `menu_name_taken` | Duplicate name within the same category, option group, or dish |
| 422 | `invalid_addon_rule` | Add-on group minimum is above its maximum, or the maximum is below 1 |
| 413 | `image_too_large` | Image upload is over 5 MB |
| 422 | `unsupported_image` | Upload is not a JPEG, PNG or WebP (checked from the file contents, not the header) |
| 503 | `service_unavailable` | Image storage failed. The provider error is logged, not returned. |
| 409 | `address_limit_reached` | A customer already has 10 saved addresses |
| 409 | `cart_restaurant_conflict` | The cart holds dishes from another restaurant. `details.current_restaurant` names it. |
| 409 | `item_unavailable` | The dish is switched off or sold out |
| 409 | `cart_empty` | Checkout needs at least one dish in the cart |
| 422 | `invalid_options` | Size or add-on choice does not match the dish's current rules |
| 422 | `quantity_limit` | More than 20 of one dish in one line |
| 422 | `cart_full` | More than 30 different lines in the cart |
| 422 | `coupon_invalid` | The coupon cannot be used. `details.reason` says why (`not_found`, `not_started`, `expired`, `wrong_restaurant`, `below_minimum`, `exhausted`). |
| 409 | `checkout_blocked` | The order cannot be placed yet. `details` lists the blocking issues. |
| 422 | `cod_unavailable` | Cash on delivery is off, or the order is above the cash limit |
| 409 | `invalid_transition` | The order cannot move to that status from its current status |
| 409 | `delay_limit` | The preparation delay would exceed 120 minutes in total |
| 400 | `payment_signature_invalid` | The checkout signature did not match. Nothing changed. |
| 409 | `payment_not_captured` | The gateway has not captured the payment yet |
| 409 | `payment_mismatch` | The payment's order or amount does not match this order |
| 409 | `payment_window_closed` | The order was not paid in time and has been closed |
| 400 | `invalid_webhook_signature` | Webhook signature missing or wrong. Nothing was stored. |
| 409 | `webhook_retry` | The event refers to a record not saved yet. The gateway retries. |
| 502 | `payment_provider_error` | The gateway call failed. The provider error is logged, not returned. |

## Health

### `GET /api/health`

Liveness probe. Does not touch external services.

- `200` `{ "status": "ok" }`

### `GET /api/health/ready`

Readiness probe. Verifies that PostgreSQL answers `SELECT 1`. When `REALTIME_BACKEND=redis` (required in production), it also pings Redis, and `checks.redis` appears.

- `200` `{ "status": "ok", "checks": { "database": "ok" } }`
- `200` with Redis configured: `{ "status": "ok", "checks": { "database": "ok", "redis": "ok" } }`
- `503` `{ "status": "degraded", "checks": { "database": "error" } }` (and `redis` is `error` when Redis fails)

Every response carries an `X-Request-ID` header. A client may send its own id (letters, digits, `.`, `_`, `-`, up to 128 characters) to trace a request through logs. Responses also carry `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, and in production `Strict-Transport-Security`.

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
- `429` `rate_limited` with a `Retry-After` header (seconds). Each attempt counts, including unknown emails. Limits are per client IP (`LOGIN_MAX_ATTEMPTS_PER_IP`, default 30) and per email (`LOGIN_MAX_ATTEMPTS_PER_EMAIL`, default 10) over `LOGIN_RATE_WINDOW_SECONDS` (default 900). With Redis, the counts are shared by all API processes.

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

## Menu

The menu belongs to one restaurant. Reads need `restaurant:view` and membership (owner, manager, staff, or platform reviewer). Writes need `restaurant:manage` and owner or manager membership. Staff see a read-only menu. Writes need the CSRF header.

Every lookup is scoped to the restaurant in the path. A dish, variant or add-on from another restaurant, or from another dish, returns `404`.

### Menu tree

`GET /api/restaurants/{id}/menu` returns every category with its dishes, variants, add-on groups and stock in one response:

```json
{
  "categories": [
    {
      "id": "...", "name": "Starters", "sort_order": 0,
      "items": [
        {
          "id": "...", "food_category_id": "...", "name": "Paneer Tikka",
          "description": "Charred cottage cheese", "food_type": "veg",
          "base_price": "249.00", "image_url": "/api/media/menu/.../photo.jpg",
          "is_available": true, "in_stock": false, "orderable": false,
          "sort_order": 0,
          "inventory": { "quantity": 0, "low_stock_threshold": 5 },
          "variants": [{ "id": "...", "name": "Large", "price_delta": "80.00", "is_available": true, "sort_order": 0 }],
          "addon_groups": [
            {
              "id": "...", "name": "Extras", "min_select": 0, "max_select": 2, "sort_order": 0,
              "addons": [{ "id": "...", "name": "Mint chutney", "price": "30.00", "is_available": true, "sort_order": 0 }]
            }
          ]
        }
      ]
    }
  ]
}
```

- `food_type`: `veg`, `non_veg` or `egg`.
- Money fields are decimal strings in rupees.
- **`orderable`** is `true` only when the manual switch (`is_available`) is on and stock is not zero. Customer ordering (Phase 06) checks this field. `in_stock` is `false` only when a tracked quantity is `0`. An untracked item (`inventory` null, or `quantity` null) is always in stock.
- The whole tree is returned without pagination. This suits the menu sizes a single restaurant has. Revisit it if a menu grows past a few hundred dishes.

### Categories

- `POST /api/restaurants/{id}/menu/categories`: `{ "name", "sort_order"? }`. `201`. `409` `menu_name_taken`.
- `PATCH /api/restaurants/{id}/menu/categories/{category_id}`: `{ "name"?, "sort_order"? }`. `200`.
- `DELETE /api/restaurants/{id}/menu/categories/{category_id}`: `204`. `409` `category_not_empty` while it has dishes.

### Dishes

- `POST /api/restaurants/{id}/menu/items`: `{ "food_category_id", "name", "description"?, "food_type", "base_price", "is_available"?, "sort_order"? }`. `201` with the dish. `422` `invalid_reference` if the category is not in this restaurant.
- `PATCH /api/restaurants/{id}/menu/items/{item_id}`: any of the fields above. Required fields cannot be `null`. Send `is_available: false` to take a dish off the menu.
- `DELETE /api/restaurants/{id}/menu/items/{item_id}`: `204`. Removes the dish's variants, add-ons, stock and image.
- `PUT /api/restaurants/{id}/menu/items/{item_id}/image`: multipart form, field `file`. JPEG, PNG or WebP up to 5 MB. The type comes from the file's leading bytes, not the `Content-Type` header. Replaces any earlier image and deletes the old object. Returns the dish.
- `DELETE /api/restaurants/{id}/menu/items/{item_id}/image`: removes the image. Returns the dish.

### Stock

- `PUT /api/restaurants/{id}/menu/items/{item_id}/inventory`: `{ "quantity": 12 | null, "low_stock_threshold"?: 5 }`. `null` quantity means not tracked. `0` means sold out. Returns the dish.

### Variants

Under `/api/restaurants/{id}/menu/items/{item_id}/variants`:

- `POST`: `{ "name", "price_delta"?, "is_available"?, "sort_order"? }`. `201` with the dish. `409` `menu_name_taken` for a duplicate name on this dish.
- `PATCH /{variant_id}` and `DELETE /{variant_id}`.

### Add-on groups and add-ons

Under `/api/restaurants/{id}/menu/items/{item_id}/addon-groups`:

- `POST`: `{ "name", "min_select"?, "max_select"?, "sort_order"? }`. A minimum of `1` or more makes the group required. `422` `invalid_addon_rule` if the minimum is above the maximum.
- `PATCH /{group_id}`: the rule is checked on the merged values, so changing only one side cannot break it.
- `DELETE /{group_id}`: removes the group and its add-ons.
- `POST /{group_id}/addons`: `{ "name", "price"?, "is_available"?, "sort_order"? }`.
- `PATCH /{group_id}/addons/{addon_id}` and `DELETE /{group_id}/addons/{addon_id}`.

### Media

`GET /api/media/{key}` serves stored images **only when `STORAGE_BACKEND=local`**, for development. Production serves images from the bucket or CDN at `MEDIA_PUBLIC_BASE_URL`. Keys that escape the storage directory return `404`.

## Discovery and favourites

Public discovery endpoints need no sign-in. For a signed-in customer each restaurant also carries `is_favourite`. For a visitor it is `null`, and the frontend shows the heart as a sign-in prompt.

Only restaurants with status `approved` are ever returned. Drafts, pending, rejected and suspended restaurants return `404` on their page and are left out of every list.

### Restaurant card

```json
{
  "id": "uuid",
  "slug": "menu-showcase-1a2b3c",
  "name": "Menu Showcase",
  "city": "Mumbai",
  "price_category": 2,
  "avg_prep_time_minutes": 25,
  "min_order_amount": "150.00",
  "cuisines": [{ "id": "uuid", "name": "North Indian", "slug": "north-indian" }],
  "is_accepting_orders": true,
  "is_open_now": true,
  "is_favourite": null
}
```

`is_open_now` is `true` only when the restaurant is accepting orders **and** the current time falls inside one of its opening windows. The clock is Asia/Kolkata (IST), not the server's timezone. Opening time is inclusive and closing time is exclusive. Overnight windows are not supported.

### `GET /api/public/home`

Homepage sections. Each list is capped, so the response stays small.

- `categories` and `cuisines`: `{ id, name, slug, restaurant_count }`, counting approved restaurants only.
- `open_now`: up to 8 restaurant cards open right now, by name.
- `newly_added`: up to 8 restaurant cards, most recently approved first.

### `GET /api/public/restaurants`

Search and filter approved restaurants. Results are paginated with `limit` (1 to 100, default 20) and `offset`. The response is `{ items, total, limit, offset }`.

| Parameter | Meaning |
| --- | --- |
| `q` | Case-insensitive substring match against restaurant names, dish names, cuisine names and category names. Up to 100 characters. `%` and `_` are matched literally. |
| `cuisine` | Repeatable cuisine slug. A restaurant matches when it has **any** of the listed cuisines. Up to 10 values. |
| `category` | Repeatable category slug, same rule as `cuisine`. Up to 10 values. |
| `price` | Repeatable price category, each `1` to `4`. A restaurant matches when it is in **any** of the listed categories. |
| `has_veg` | `true` returns restaurants with at least one **available** vegetarian dish. |
| `open_now` | `true` returns restaurants that are open right now (same rule as `is_open_now`). |
| `sort` | `name` (default), `prep_time`, `price_low` or `price_high`. Ties are broken by name. |

Filters combine with AND across parameter types. Repeated values inside one parameter combine with OR.

Search is a substring match, not full-text search. It has no typo tolerance and no relevance ranking.

### `GET /api/public/restaurants/{slug}`

The restaurant page: the card plus `description`, `phone`, the address fields, `categories`, `operating_hours` (seven entries, `day_of_week` 0 is Monday, `null` times for closed days) and `menu`.

`menu` has the same shape as the menu tree. Each dish carries `orderable`, so sold-out dishes are shown greyed out rather than hidden. Variants and add-on groups are read-only here. Ordering is not built yet.

Unknown or non-public slugs return `404`.

### Favourites

Saving a restaurant needs a signed-in customer (`profile:read`). Anonymous callers get `401`, and an unsafe request with cookies but no CSRF header gets `403`. The same rules apply to all three endpoints below.

- `GET /api/favourites?limit=&offset=`: saved restaurants as a paginated list of cards, with `is_favourite` set to `true`.
- `PUT /api/favourites/{restaurant_id}`: save a restaurant. `204`. Saving twice is safe. A restaurant that is not publicly visible returns `404`, so suspended or unapproved restaurants cannot be saved.
- `DELETE /api/favourites/{restaurant_id}`: remove a saved restaurant. `204`. Removing one that is not saved is also `204`.

A restaurant that is suspended later disappears from the favourites list. It is not deleted, so it reappears if it is reactivated.

## Addresses

Delivery addresses belong to one customer. Every lookup is scoped to the signed-in customer, so another customer's address returns `404`. Reads need `profile:read`. Writes need `profile:update` and the CSRF header.

### Address object

```json
{
  "id": "uuid",
  "label": "Home",
  "recipient_name": "Asha Rao",
  "phone": "9876543210",
  "line1": "12 MG Road",
  "line2": null,
  "landmark": "Opposite the post office",
  "city": "Mumbai",
  "state": "Maharashtra",
  "postal_code": "400001",
  "is_default": true
}
```

Rules:

- Up to 10 addresses per customer (`409` `address_limit_reached`).
- The first address is the default automatically. At most one address is the default; setting another one moves the flag.
- `postal_code` is exactly six digits. `phone` is 10 to 15 digits, with an optional leading `+`.
- `recipient_name`, `phone`, `line1`, `city`, `state` and `postal_code` can be changed but never cleared (`422`).
- No delivery-area check yet. Addresses are saved as entered (see [PRD.md](PRD.md) limits).

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/addresses` | All addresses, default first. Not paginated (at most 10). |
| POST | `/api/addresses` | Create. `201`. |
| PATCH | `/api/addresses/{id}` | Partial update. `"is_default": true` makes it the default. |
| DELETE | `/api/addresses/{id}` | `204`. Deleting the default leaves the customer without one. |

## Cart

The cart belongs to the signed-in customer and holds dishes from **one restaurant**. Reads and writes need `profile:read`. Writes need the CSRF header.

Prices are never stored in the cart. Every response recalculates each line from the live menu, so a price change shows up immediately.

### Cart object

`GET /api/cart` returns:

```json
{
  "restaurant": { "id": "uuid", "slug": "spice-route-1a2b3c", "name": "Spice Route",
                  "is_accepting_orders": true, "is_open_now": true, "min_order_amount": "150.00" },
  "lines": [
    {
      "id": "uuid",
      "menu_item_id": "uuid",
      "name": "Butter Chicken",
      "food_type": "non_veg",
      "variant": { "id": "uuid", "name": "Full", "price_delta": "80.00" },
      "addons": [{ "id": "uuid", "name": "Naan", "price": "30.00" }],
      "quantity": 2,
      "unit_price": "430.00",
      "line_total": "860.00",
      "issues": []
    }
  ],
  "item_count": 2,
  "subtotal": "860.00",
  "issues": [],
  "can_checkout": true
}
```

- `unit_price` is the dish price plus the chosen size and add-ons.
- `issues` on a line describe that line. `issues` at the top level describe the restaurant. Each issue has `code` and `message`.
- `can_checkout` is `true` only when the cart has lines and no issue blocks an order. Checkout re-checks everything.

Issue codes:

| Code | Level | Meaning |
| --- | --- | --- |
| `item_unavailable` | line | The restaurant switched the dish off |
| `sold_out` | line | Tracked stock is zero |
| `variant_unavailable` | line | The chosen size is switched off |
| `addon_unavailable` | line | A chosen add-on is switched off |
| `options_changed` | line | The menu changed: a size is now required, or an add-on group rule no longer holds. Remove and add the dish again. |
| `restaurant_unavailable` | restaurant | The restaurant is suspended or not approved |
| `restaurant_closed` | restaurant | Not accepting orders, or outside opening hours (Asia/Kolkata) |
| `below_minimum` | restaurant | Food subtotal is below the restaurant's minimum order |

### Endpoints

- `GET /api/cart`: the cart, validated against the live menu.
- `POST /api/cart/items`: `{ "menu_item_id", "variant_id"?, "addon_ids"?, "quantity"? }`. `201` with the cart.
- `PATCH /api/cart/items/{line_id}`: `{ "quantity": 1..20 }`. Returns the cart.
- `DELETE /api/cart/items/{line_id}`: remove a line. Returns the cart.
- `DELETE /api/cart`: empty the cart. `204`.

Rules for adding a dish:

- The dish must belong to a publicly visible restaurant. Otherwise `404`.
- A switched-off or sold-out dish returns `409` `item_unavailable`.
- If the dish has sizes, `variant_id` is required. `addon_ids` must satisfy each group's minimum and maximum. Errors return `422` `invalid_options` with a message that names the problem.
- Adding the same dish with the same size and add-ons increases the existing line's quantity.
- Quantity is 1 to 20 per line (`422` `quantity_limit`). A cart holds up to 30 lines (`422` `cart_full`).
- Adding a dish from a different restaurant while the cart has lines returns `409` `cart_restaurant_conflict`. `details.current_restaurant` names the restaurant. Clear the cart first. An empty cart can switch restaurants.
- Adding a dish from a restaurant that is closed or below its minimum is allowed. The cart then shows the issue.

Deleting a dish, a size or an add-on from the menu also changes the cart. Deleting a dish or size removes its lines. Deleting an add-on removes it from the line, which then usually shows `options_changed`.

## Checkout

`POST /api/checkout/quote` prices the cart for one delivery address. It saves nothing. Placing the order is `POST /api/orders` below.

Request:

```json
{ "address_id": "uuid", "coupon_code": "SAVE50" }
```

`coupon_code` is optional and case-insensitive.

Response (`200`): the restaurant, lines (same shape as the cart), the address, the applied coupon, `totals`, `issues`, and `can_place_order`. Place the order with `POST /api/orders`, which prices the cart again on the server.

```json
{
  "totals": {
    "subtotal": "320.00",
    "discount": "50.00",
    "taxable_amount": "270.00",
    "tax_percent": "5.00",
    "tax": "13.50",
    "delivery_fee": "40.00",
    "total": "323.50",
    "currency": "INR"
  },
  "can_place_order": true,
  "issues": []
}
```

Pricing rules (`app/modules/pricing/engine.py`, unit-tested):

1. Each line's `unit_price` is the dish price plus the size and add-ons. Line totals are `unit_price × quantity`.
2. The subtotal is the sum of line totals.
3. A coupon reduces the subtotal. A percentage coupon can have a cap (`max_discount`). The discount never exceeds the subtotal.
4. GST is charged on the subtotal after discount, at `FOOD_GST_PERCENT`.
5. The delivery fee is `DELIVERY_FEE`, waived when the subtotal before discount reaches `FREE_DELIVERY_THRESHOLD`.
6. `total = taxable_amount + tax + delivery_fee`.
7. Every amount is rounded to paise, half up.

The default rates (GST 5%, fee ₹40, free above ₹500) are placeholders set in settings. They are not confirmed tax or commercial terms. Change them through the environment variables above before launch.

Coupon errors return `422` `coupon_invalid` with `details.reason`:

| `reason` | When |
| --- | --- |
| `not_found` | Unknown or inactive code |
| `not_started` | Before `starts_at` |
| `expired` | At or after `ends_at` |
| `wrong_restaurant` | The coupon is tied to another restaurant |
| `below_minimum` | Subtotal is below the coupon's minimum order |

Other errors: `404` if the address is not yours, `409` `cart_empty` if there is nothing to price.

`issues` lists everything blocking an order. `can_place_order` is `false` while any issue remains. The quote still returns `200` so the page can show the totals and the reasons together.

Coupons are created and changed through the admin endpoints (`/api/admin/coupons`, Phase 11). A coupon with `usage_limit` set stops counting after that many orders; cancelled, rejected or failed orders give their use back.

## Orders

An order is created from the cart in one step. Amounts, dish names, prices and the delivery address are copied into the order at that moment, so later menu or address edits never change it. Every status change is recorded in `history`. Statuses are listed in [ORDER_LIFECYCLE.md](ORDER_LIFECYCLE.md).

### Order object

```json
{
  "id": "uuid",
  "order_number": "ZMK7P2QA3",
  "status": "placed",
  "payment_method": "cod",
  "payment_status": "cod_due",
  "restaurant_id": "uuid",
  "restaurant_name": "Spice Route",
  "item_count": 2,
  "total": "672.00",
  "currency": "INR",
  "created_at": "2026-12-21T07:30:00Z",
  "items": [
    { "id": "uuid", "name": "Butter Chicken", "food_type": "non_veg", "variant_name": null,
      "addons": [{ "name": "Extra gravy", "price": "30.00" }],
      "unit_price": "320.00", "quantity": 2, "line_total": "640.00" }
  ],
  "address": { "recipient_name": "Asha Rao", "phone": "9876543210", "line1": "12 MG Road", "line2": null,
               "landmark": null, "city": "Mumbai", "state": "Maharashtra", "postal_code": "400001" },
  "totals": { "subtotal": "640.00", "discount": "0.00", "taxable_amount": "640.00", "tax_percent": "5.00",
              "tax": "32.00", "delivery_fee": "0.00", "total": "672.00", "currency": "INR" },
  "coupon_code": null,
  "cancellation_reason": null,
  "placed_at": "2026-12-21T07:30:00Z",
  "pending_expires_at": null,
  "can_cancel": true,
  "can_retry_payment": false,
  "history": [{ "from_status": null, "to_status": "placed", "note": null, "created_at": "..." }],
  "payments": [{ "provider": "cod", "status": "cod_pending", "failure_reason": null, "created_at": "..." }],
  "refunds": []
}
```

The list endpoint returns the same object without `items`, `address`, `totals`, `history`, `payments` and `refunds`.

### Endpoints (customer)

Customers hold `profile:read`. Every order is private to the customer who placed it: another customer gets `404`.

| Method and path | Purpose |
| --- | --- |
| `POST /api/orders` | Place an order from the cart. Returns `201` `{ "order", "checkout" }`. `checkout` is set only for online payment. |
| `GET /api/orders?limit=` | Orders newest first. `limit` is 1–50, default 20. |
| `GET /api/orders/{id}` | One order with its history |
| `POST /api/orders/{id}/cancel` | Cancel. Body `{ "reason": "..." }` is optional. |
| `POST /api/orders/{id}/payment-attempts` | Start another online attempt while the order is `pending_payment`. Returns `201` with the checkout fields. |
| `POST /api/orders/{id}/payments/razorpay/verify` | Confirm a checkout with the gateway. Body: `razorpay_order_id`, `razorpay_payment_id`, `razorpay_signature`. Returns the order. |

Place order body:

```json
{
  "address_id": "uuid",
  "coupon_code": "SAVE50",
  "payment_method": "razorpay",
  "client_request_id": "0b8f0c2e-6f1a-4c9e-9d1e-2f7a6b3c4d5e"
}
```

`payment_method` is `razorpay` or `cod`. `client_request_id` (8–64 characters, letters, digits, `-` and `_`) is generated by the browser once per checkout. Sending the same id again returns the same order and does not create a second one, even after the cart has been emptied.

Placement runs in one transaction with the cart locked. It re-checks the cart (the same rules as the quote), reserves stock for each dish, counts the coupon use, saves the order and empties the cart. Errors:

- `409 checkout_blocked`: closed, sold out, below minimum, or the restaurant is not taking orders. Nothing changes.
- `409 item_unavailable`: not enough stock for a dish.
- `422 coupon_invalid`: the coupon was used up, or the other coupon reasons.
- `422 cod_unavailable`: see [PAYMENT_FLOW.md](PAYMENT_FLOW.md).
- `503 service_unavailable`: online payment is not configured on this server.

Cancellation (`POST /cancel`) is allowed while the order is `pending_payment` or `placed`. A cash order is cancelled at once. A paid order moves to `refund_pending` and is refunded through the gateway. Once the restaurant accepts, the customer cannot cancel (`409 invalid_transition`).

### Endpoints (restaurant)

Restaurant staff hold `restaurant:view`. Non-members get `404`, as for any restaurant they cannot see. Platform administrators can read but cannot change status.

| Method and path | Purpose |
| --- | --- |
| `GET /api/restaurants/{id}/orders?status=placed&status=confirmed&limit=` | Orders for the restaurant, newest first, as full order objects (items, address, history). Repeat `status` to filter. |
| `GET /api/restaurants/{id}/orders/summary?days=7` | Dashboard figures for the last 1–31 restaurant days (see below) |
| `GET /api/restaurants/{id}/orders/{order_id}` | One order |
| `POST /api/restaurants/{id}/orders/{order_id}/status` | Body `{ "to_status": "confirmed" \| "preparing" \| "ready_for_pickup" \| "rejected", "reason": "..." }` |
| `POST /api/restaurants/{id}/orders/{order_id}/delay` | Body `{ "minutes": 5 to 60 }`. Adds to the preparation time shown to the customer. Only after the order is accepted. The total cannot exceed 120 minutes (`409 delay_limit`). |

Rejecting an unpaid cash order sets it to `rejected` and returns the stock. Rejecting a paid order sets it to `refund_pending` and starts the refund.

### Dashboard summary

`GET /api/restaurants/{id}/orders/summary?days=7` covers the last `days` restaurant days, India time, counting today.

```json
{
  "days": 7, "from_date": "2026-12-16", "to_date": "2026-12-22",
  "orders": 42, "open_orders": 3, "revenue": "18450.00",
  "average_acceptance_minutes": "4.2",
  "by_status": { "delivered": 30, "rejected": 2, "placed": 3 },
  "top_items": [{ "name": "Butter Chicken", "quantity": 51, "revenue": "16320.00" }],
  "daily": [{ "date": "2026-12-16", "orders": 6, "revenue": "2640.00" }]
}
```

Revenue includes orders that were accepted or are in progress or delivered. Cancelled, rejected, unpaid and refunded orders are excluded. `average_acceptance_minutes` is the mean time from placement to acceptance, or `null` when nothing was accepted in the period. The top dishes are the five best sellers by quantity.

## Payments

### `POST /api/payments/razorpay/webhook`

Called by Razorpay. It needs no session cookie. The request is accepted only when the `X-Razorpay-Signature` header matches the raw body under the webhook secret. Each event is stored once by its `X-Razorpay-Event-Id`; a repeat is answered `200` and ignored. Handled events: `payment.captured`, `payment.failed`, `refund.processed`, `refund.failed`. Other events are stored and ignored. See [PAYMENT_FLOW.md](PAYMENT_FLOW.md) for setup.

## Delivery

Partners apply with `profile:read` (any signed-in user). Every other route needs `delivery:work`, which an administrator grants on approval. Each action also checks that the partner is `approved`, so a suspended partner is refused with `403 partner_not_approved`.

Assignment works like this. When the restaurant marks an order `ready_for_pickup`, a delivery is created and offered to the best eligible partner: approved, online, below capacity, not already offered this delivery, and within `DELIVERY_SEARCH_RADIUS_KM` of the restaurant when both have a location. The nearest wins, then the partner with less work, then the earliest registered. An offer lasts `DELIVERY_OFFER_TIMEOUT_SECONDS`. A decline or a timeout moves it to the next partner. After `DELIVERY_MAX_OFFERS` offers the delivery is `assignment_failed`. A delivery with no free partner waits as `searching`. When a partner goes online, waiting deliveries are offered to them.

Offers are checked and expired when partners call the API. See the limits in [PRD.md](PRD.md).

### Delivery partner object

| Field | Notes |
| --- | --- |
| `id`, `status`, `availability` | `status`: `pending_review`, `approved`, `rejected`, `suspended`. `availability`: `offline` or `online`. |
| `vehicle_type`, `vehicle_number`, `city` | `vehicle_type`: `bicycle`, `scooter`, `motorcycle`, `car`. |
| `review_note` | Reason given on rejection or suspension. |
| `last_location_at` | Time of the last location share. |

### Delivery object

| Field | Notes |
| --- | --- |
| `status` | `searching`, `offered`, `assigned`, `picked_up`, `out_for_delivery`, `delivered`, `assignment_failed`. |
| `order_number`, `total`, `payment_method` | Copied from the order. |
| `restaurant_name`, `restaurant_address` | Where to collect the order. |
| `customer`, `customer_phone` | Delivery address and phone. `null` unless the partner holds the delivery and it is not yet delivered. |
| `cod_amount`, `cod_collected_at` | For cash orders: the amount to collect and when it was confirmed. |
| `history` | Status changes, newest last: `from_status`, `to_status`, `actor`, `note`, `created_at`. |

### Endpoints (partner)

- `POST /api/delivery/partner`: apply. Body: `{ "vehicle_type", "vehicle_number"?, "city" }`. Returns `201` with the partner. A second application returns `409 already_registered`.
- `GET /api/delivery/partner`: own application and status. `404` if none.
- `POST /api/delivery/partner/availability`: `{ "online": true }`. Going online offers any waiting deliveries.
- `POST /api/delivery/partner/location`: `{ "latitude", "longitude" }`. Stored as a history row and as the last known location.
- `GET /api/delivery/offers`: open offers with `restaurant_name`, `restaurant_city`, `distance_km` (straight line), `cod_amount`, `expires_at`. The customer's address is not included.
- `POST /api/delivery/offers/{offer_id}/accept`: returns the delivery. `409 offer_closed` if it expired or was taken, `409 capacity_reached` if the partner is at their limit.
- `POST /api/delivery/offers/{offer_id}/decline`: `204`. The delivery moves on to the next partner.
- `GET /api/delivery/deliveries?limit=`: own deliveries, newest first. Doubles as history.
- `GET /api/delivery/deliveries/{id}`: one delivery with its history. `404` for other partners' deliveries.
- `POST /api/delivery/deliveries/{id}/pickup`: `assigned` to `picked_up`. The order moves to `picked_up`.
- `POST /api/delivery/deliveries/{id}/start`: `picked_up` to `out_for_delivery`. The order moves to `out_for_delivery`.
- `POST /api/delivery/deliveries/{id}/complete`: `{ "cash_collected": true }`. `out_for_delivery` to `delivered`. For cash orders `cash_collected` must be `true` (`422 cash_not_collected` otherwise). The order is marked paid.
- `POST /api/delivery/deliveries/{id}/release`: `{ "reason"? }`. Gives back an `assigned` delivery before pickup. It returns to the search, and this partner is not offered it again.
- `GET /api/delivery/stats`: `delivered_total`, `delivered_today`, `cod_collected_total`, `open_deliveries`, `pending_offers`.

Out-of-order steps return `409 invalid_delivery_transition`.

### Endpoints (administrator)

All require `admin:delivery_partners:review`.

- `GET /api/admin/delivery-partners?status=&limit=&offset=`: applications, oldest first. Includes the applicant's name and email.
- `POST /api/admin/delivery-partners/{id}/approve`: `pending_review` to `approved`. Grants `delivery_partner`.
- `POST /api/admin/delivery-partners/{id}/reject`: `{ "reason" }` (3–500 characters). `pending_review` to `rejected`.
- `POST /api/admin/delivery-partners/{id}/suspend`: `{ "reason" }`. `approved` to `suspended`. Revokes `delivery_partner`.

## Notifications

Any signed-in user, with `profile:read`. Each user sees only their own.

- `GET /api/notifications?limit=`: newest first, with `unread_count`. Each item has `id`, `kind`, `title`, `body`, `data` (for example `order_id`), `created_at` and `read_at`.
- `POST /api/notifications/{id}/read`: marks one as read. Repeating it keeps the first read time. `404` for someone else's notification.
- `POST /api/notifications/read-all`: returns `{ "updated": n }`.

Kinds: `order.placed`, `order.confirmed`, `order.preparing`, `order.ready_for_pickup`, `order.picked_up`, `order.out_for_delivery`, `order.delivered`, `order.rejected`, `order.cancelled`, `order.refunded` (customers); `restaurant.order_placed` (restaurant owner and staff); `delivery.offer`, `delivery.approved`, `delivery.rejected`, `delivery.suspended` (delivery partners).

Notifications marked for email are also sent by email (see the worker in [ARCHITECTURE.md](ARCHITECTURE.md)): order delivered, rejected, cancelled and refunded, and delivery application decisions.

## Real-time (WebSocket)

`GET /api/ws` upgrades to a WebSocket. It needs the signed-in session cookie. A connection from an origin that is not in `CORS_ORIGINS` is refused with close code 1008. Every connection receives its own `user` events (notifications, offers) without subscribing.

Client messages (JSON):

- `{ "action": "subscribe", "topic": "order:<id>" }`: the customer who placed the order. Receives `order.status`, `delivery.status` and `delivery.location` (the partner's location while they carry the order).
- `{ "action": "subscribe", "topic": "restaurant:<id>" }`: owner and staff of the restaurant. Receives `order.status` and `order.placed`-style updates for that restaurant. Platform administrators are refused.
- `{ "action": "unsubscribe", "topic": "..." }`, `{ "action": "ping" }`.

Server messages: `{ "type", "topic", "data", "at" }`. Types: `connected`, `subscribed`, `unsubscribed`, `pong`, `ping` (every 25 seconds), `error` (`data.code`: `forbidden`, `invalid_json`, `invalid_message`, `unknown_action`, `too_many_topics`), `notification`, `order.status`, `delivery.status`, `delivery.location`, and `resync`.

Events are advisory. Anything that matters is also stored, so after a reconnect or a `resync` the client refetches. Events are published only after the change commits. A socket is closed if it cannot keep up; the client reconnects and refetches.

## Platform administration

All routes sit under `/api/admin`. Each one names the permission it needs (see [AUTHENTICATION.md](AUTHENTICATION.md)). Customers and other roles receive `403`. Suspending a user returns `409` with `cannot_suspend_self` or `cannot_suspend_admin`. Coupon codes are unique and stored in capitals (`coupon_code_taken`).

| Method and path | Permission | Purpose |
| --- | --- | --- |
| `GET /dashboard?days=1..90` | `admin:dashboard:view` | Orders, revenue, commission, open work and daily totals. Revenue counts only settled statuses. |
| `GET /users?q=&role=` | `admin:users:manage` | Search accounts. |
| `POST /users/{id}/suspend` | `admin:users:manage` | Requires `reason`. Blocks sign-in and revokes refresh tokens. |
| `POST /users/{id}/reactivate` | `admin:users:manage` | Lifts a suspension. |
| `GET /coupons`, `POST /coupons`, `PATCH /coupons/{id}` | `admin:coupons:manage` | Create platform or restaurant coupons; pause, extend or limit them. |
| `GET /settings`, `PUT /settings` | `admin:commissions:manage` | Default commission percent. |
| `GET /commissions` | `admin:commissions:manage` | Each restaurant with its override and effective rate. |
| `PUT /restaurants/{id}/commission` | `admin:commissions:manage` | Set an override, or send `{"percent": null}` to remove it. |
| `GET /orders`, `GET /payments`, `GET /refunds` | `admin:orders:view` / `admin:payments:view` | Read-only monitoring lists. |
| `GET /audit-logs` | `admin:audit:view` | Newest first; filter by `entity_type` or `actor_user_id`. |
| `GET /delivery-partners`, `POST …/{id}/reinstate` | `admin:delivery_partners:review` | Partner list, and reinstatement of suspended riders. Approve, reject and suspend are documented under [Delivery](#delivery). |

Every change made through these routes writes an audit entry: `user.suspend`, `user.reactivate`, `coupon.create`, `coupon.update`, `settings.default_commission`, `commission.update`, `delivery_partner.approve`, `delivery_partner.reject`, `delivery_partner.suspend` and `delivery_partner.reinstate`.

## Platform review

All routes require `admin:restaurants:review`.

- `GET /api/admin/restaurants?status=pending_approval&limit=&offset=`: review queue, oldest submissions first. `status` is optional.
- `POST /api/admin/restaurants/{id}/approve`: `pending_approval` to `approved`.
- `POST /api/admin/restaurants/{id}/reject`: `{ "reason": "..." }` (5–500 characters). `pending_approval` to `rejected`. Also stops order acceptance.
- `POST /api/admin/restaurants/{id}/suspend`: `{ "reason": "..." }`. `approved` to `suspended`.
- `POST /api/admin/restaurants/{id}/reactivate`: `suspended` to `approved`.

Each action writes an `audit_logs` row in the same transaction. Invalid transitions return `409` `invalid_status_transition`.
