# Database

PostgreSQL 17, accessed through SQLAlchemy 2.0 (async) with the psycopg 3 driver. Schema changes go through Alembic migrations only.

## Current schema

| Revision | Description |
| --- | --- |
| `e6c72505c9bc` | Baseline (empty) |
| `46ea0a53cba7` | Authentication, roles and permissions, refresh tokens. Seeds roles and permissions. |
| `8ed5b6fca4ed` | Restaurants, operating hours, categories, cuisines, team members, audit log. Seeds the `restaurant_staff` role and restaurant permissions. |
| `3f3b13d27540` | Menu management: food categories, dishes, variants, add-on groups and add-ons, stock levels. |
| `ec807d9afc7b` | Favourites: customers' saved restaurants. |
| `80769302e722` | Cart and checkout: delivery addresses, carts and cart lines, coupons. |

### Cart, address and coupon tables (revision `80769302e722`)

**user_addresses**: a customer's delivery addresses. At most one row per customer has `is_default` set, enforced by the partial unique index `ix_user_addresses_one_default`. The API limits each customer to 10 rows.

**carts**: one row per customer (unique on `user_id`). `restaurant_id` is the restaurant every line comes from. The row stays when its lines are removed, so an empty cart still has a restaurant until it is cleared or a dish from another restaurant is added.

**cart_items**: one row per line. `quantity` is checked to 1 to 20. `variant_id` is nullable. Deleting the dish or size from the menu removes the line.

**cart_item_addons**: the add-ons chosen for a line. The primary key is `(cart_item_id, addon_id)`. Deleting an add-on from the menu removes it from the line.

**coupons**: discount codes. `code` is unique and stored in upper case (checked by a constraint). `discount_type` is `percent` or `flat`. Percentages are at most 100. `restaurant_id` NULL means the coupon works everywhere. Usage counts are not stored yet. They arrive with `coupon_redemptions` in Phase 07.

Prices are not stored in the cart. Money is `NUMERIC(10, 2)`, and every amount is recalculated from the menu on each request.

### Orders, payments and refunds (revision `49347504ccc9`)

**orders**: one row per placed order. `order_number` is a short human code (`ZM` plus 8 characters). `client_request_id` is unique per customer (`client_request_once`), so a repeated checkout returns the same order. Recipient, phone and address, restaurant name, dish prices and totals are copied at placement. `status` and `payment_status` are checked against the enums in `app/modules/orders/constants.py`. `stock_released` records that reserved stock and coupon use were given back, so this happens once. `pending_expires_at` is set for online orders and indexed with `status` for the expiry check. `coupon_id` is set NULL if the coupon is deleted, and `coupon_code` keeps the code.

**order_items**: one row per line. `name`, `food_type`, `variant_name` and the `addons` JSON (`[{name, price}]`) are snapshots. `menu_item_id` is kept for stock and reporting and set NULL if the dish is deleted.

**order_status_history**: append-only. One row for each status change with `from_status`, `to_status`, `actor` (`customer`, `restaurant`, `payment`, `system`, `delivery`), `actor_user_id` and `note`.

**payments**: one row per payment attempt. Online attempts carry the gateway `provider_order_id` and, once paid, `provider_payment_id` (both unique). Cash orders have one row with status `cod_pending`. `status` is `created`, `paid`, `failed`, `refunded` or `cod_pending`.

**payment_webhook_events**: one row per verified gateway event. `event_id` is unique, which makes a redelivered event a no-op. `payload` keeps the event as received. `processed_at` is set when the event has been applied.

**refunds**: one row per refund request, with `provider_refund_id` (unique), `status` (`pending`, `processed`, `failed`) and the reason.

**coupons** gained `usage_limit` (NULL = unlimited) and `redemption_count`, with checks that the count is never negative and never above the limit. This replaces a separate redemptions table for now. It counts orders, not customers, so per-customer limits are not enforced yet.

### Favourites table (revision `ec807d9afc7b`)

**delivery_partners**: one profile per user (`user_id` unique). `status` is `pending_review`, `approved`, `rejected` or `suspended`. `availability` is `offline` or `online`. The last known location (`last_latitude`, `last_longitude`, `last_location_at`) is what assignment uses. `review_note` holds the rejection or suspension reason. Checks cover every enum and the coordinate range.

**deliveries**: one row per ready order (`order_id` unique). `status` is `searching`, `offered`, `assigned`, `picked_up`, `out_for_delivery`, `delivered` or `assignment_failed`. `partner_id` is set when a partner accepts and cleared if the partner gives the delivery back. `offer_count` is capped at 20 by a check and at `DELIVERY_MAX_OFFERS` by the service. `cod_amount` is set only for cash orders, and `cod_collected_at` when the partner confirms the cash.

**delivery_offers**: one row per partner offered a delivery. Each partner appears at most once per delivery (`one_offer_per_partner`), so a declined offer is never repeated to the same partner. A partial unique index allows only one `offered` row per delivery at any time. `status` is `offered`, `accepted`, `rejected`, `expired` or `released`. `distance_km` is the value used for ranking.

**delivery_status_history**: append-only, like `order_status_history`: `from_status`, `to_status`, `actor` (`system`, `partner`, `admin`), `actor_user_id` and `note`.

**delivery_locations**: location pings from a partner, with `recorded_at`. Indexed by partner and time.

**notifications**: one row per message for one user, kept so it can be read later. `kind`, `title`, `body`, and `data` (JSON with ids for linking). `read_at` is set when read. Email: `email_requested` (set for the messages that should also be emailed), `email_sent_at`, and `email_attempts` (at most 5). A partial index covers messages waiting for email.

**favourites**: one row per customer and saved restaurant. The primary key is `(user_id, restaurant_id)`, so saving twice cannot create a duplicate. Both foreign keys cascade on delete. There is an index on `restaurant_id`. Discovery does not add extra columns here: visibility and open state come from the restaurant itself.

### Menu tables (revision `3f3b13d27540`)

**food_categories**: a restaurant's own menu sections. Unique on `(restaurant_id, name)`. Separate from the platform-wide `restaurant_categories`.

**menu_items**: one row per dish.

| Column | Type | Notes |
| --- | --- | --- |
| `restaurant_id` | uuid, FK → restaurants, CASCADE | Indexed |
| `food_category_id` | uuid, FK → food_categories, RESTRICT | A category with dishes cannot be deleted |
| `name` | varchar(120) | |
| `description` | text, nullable | |
| `food_type` | varchar(10) | CHECK: `veg`, `non_veg`, `egg` |
| `base_price` | numeric(10,2) | CHECK: greater than 0 |
| `image_key` | varchar(255), nullable | Storage key. The URL is derived when the response is built. |
| `is_available` | boolean | Manual switch |
| `sort_order` | integer | |

**menu_item_variants**: size or portion options. `price_delta` is numeric(10,2), CHECK `>= 0`. Unique on `(menu_item_id, name)`. Cascades from the dish.

**menu_item_addon_groups**: selection rules. `min_select` CHECK `>= 0`, `max_select` CHECK `>= 1`, and `min_select <= max_select`. Unique on `(menu_item_id, name)`.

**menu_item_addons**: options within a group. `price` numeric(10,2), CHECK `>= 0`. Unique on `(addon_group_id, name)`.

**inventory**: stock per dish. `quantity` integer, nullable (NULL means not tracked), CHECK `>= 0`. `low_stock_threshold` integer, default 5. `menu_item_id` is unique, so each dish has at most one row. Orders decrement this table from Phase 07.

Deleting a dish cascades to its variants, add-on groups, add-ons and inventory row. Images are removed from storage by the application after the commit, not by the database.

### Tables

Restaurant tables (revision `8ed5b6fca4ed`):

**restaurants**: one row per restaurant.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid, PK | |
| `owner_user_id` | uuid, FK → users | Indexed. Ownership is not transferable yet. |
| `slug` | varchar, unique | Generated from the name, with a random 6-hex suffix |
| `name`, `phone`, `address_line1`, `city`, `state`, `postal_code` | varchar | Required on registration |
| `description`, `email`, `address_line2` | varchar, nullable | |
| `latitude`, `longitude` | numeric(9,6), nullable | Sent together; the API rejects one without the other |
| `fssai_license_number` | varchar(14), nullable | Required before submission |
| `gst_number` | varchar(15), nullable | |
| `price_category` | smallint | 1–4 |
| `avg_prep_time_minutes` | integer | 5–180 |
| `min_order_amount` | numeric(10,2) | |
| `currency` | varchar(3) | Default `INR` |
| `status` | varchar | CHECK: `draft`, `pending_approval`, `approved`, `rejected`, `suspended` |
| `is_accepting_orders` | boolean | Forced to `false` on rejection |
| `rejection_reason` | text, nullable | Set on rejection and suspension |
| `submitted_at`, `reviewed_at` | timestamptz, nullable | |
| `reviewed_by_user_id` | uuid, FK → users, nullable | |
| `created_at`, `updated_at` | timestamptz | UTC |

**restaurant_operating_hours**: `restaurant_id`, `day_of_week` (0 = Monday … 6 = Sunday), `is_closed`, `opens_at`, `closes_at` (time, nullable). Unique on `(restaurant_id, day_of_week)`. Replaced as a set of seven rows.

**cuisines** and **restaurant_categories**: reference data. `id`, `name` (unique), `slug` (unique), `is_active`, timestamps.

**restaurant_category_links** and **restaurant_cuisine_links**: many-to-many join tables linking restaurants to categories and cuisines.

**restaurant_staff**: team membership.

| Column | Type | Notes |
| --- | --- | --- |
| `restaurant_id`, `user_id` | uuid, FK | Unique together |
| `role` | varchar | CHECK: `manager` or `staff`. The owner is not a row here. |

**audit_logs**: `id`, `actor_user_id` (FK → users, nullable), `action`, `entity_type`, `entity_id` (string, so it can hold any id), `details` (jsonb), `created_at`. Written in the same transaction as the change it records.

Auth tables:

**users**: one row per account.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid, PK | |
| `email` | varchar(320), unique | Stored lowercase |
| `password_hash` | varchar(255) | Argon2id. Never returned by the API. |
| `full_name` | varchar(120) | |
| `phone` | varchar(20), nullable | |
| `is_active` | boolean, default true | `false` = suspended |
| `failed_login_attempts` | integer, default 0 | Reset on successful login |
| `locked_until` | timestamptz, nullable | Set after 5 consecutive failures |
| `last_login_at` | timestamptz, nullable | |
| `created_at`, `updated_at` | timestamptz | UTC |

**roles**: `id`, `name` (unique), `description`, `created_at`, `updated_at`.

**permissions**: `id`, `code` (unique, e.g. `profile:read`), `description`.

**role_permissions**: `role_id` → roles, `permission_id` → permissions. Composite primary key. Cascades on delete.

**user_roles**: `user_id` → users, `role_id` → roles, `assigned_at`. Composite primary key. Cascades on delete.

**refresh_tokens**: one row per issued refresh token.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid, PK | |
| `user_id` | uuid, FK → users, indexed | Cascades on delete |
| `family_id` | uuid, indexed | Shared by all tokens rotated from one login |
| `token_hash` | varchar(64), unique | SHA-256 of the token. The raw token is never stored. |
| `user_agent` | varchar(255), nullable | |
| `created_at`, `expires_at`, `revoked_at` | timestamptz | `revoked_at` set on rotation, logout, or reuse detection |

### Seed data

Permissions: `profile:read`, `profile:update`, `admin:users:manage`, `restaurant:create`, `restaurant:view`, `restaurant:manage`, `admin:restaurants:review`, `admin:catalog:manage`.

Roles: `customer`, `restaurant_owner`, `restaurant_staff`, `delivery_partner`, `super_admin`. See [AUTHENTICATION.md](AUTHENTICATION.md) for grants.

The seed is written as SQL inside the migration, so it does not depend on application code. If you add a permission code to `app/core/permissions.py`, add it in a new migration as well.

### Platform tables (revision `4df9c3dc9715`)

- `platform_settings`: key (primary key), JSONB `value`, `updated_at`, `updated_by_user_id`. Holds `default_commission_percent`.
- `restaurant_commissions`: `restaurant_id` (primary key, cascades on delete), `percent` as `NUMERIC(5,2)` with a check between 0 and 100, `updated_at`, `updated_by_user_id`. A missing row means the restaurant uses the platform default.

The same revision inserts the six `admin:*` permission codes and grants them to `super_admin`. Its downgrade removes them.

## Conventions

- **Primary keys**: UUID for all entities.
- **Constraint names**: generated from the naming convention in `app/core/database.py`, so migrations are deterministic.
- **Timestamps**: timezone-aware, stored in UTC. Use `app.shared.time.utc_now()`.
- **Relationships**: loaded explicitly. Relationship defaults are `lazy="raise"` to prevent accidental N+1 queries.
- **Money**: `NUMERIC(12, 2)` with an explicit currency column where needed (INR by default). Used from Phase 06.
- **Soft deletion**: only where business rules require it.
- **Order and payment amounts**: always recalculated by the backend. Frontend totals are never trusted.
- **Order items**: store name, price, tax and variant snapshots at purchase time.

## Planned entity groups

From [masterprompt.md](masterprompt.md) §7. Each table is introduced in the phase that needs it, with its own migration.

| Group | Tables | Phase |
| --- | --- | --- |
| Identity | ~~users, roles, permissions, user_roles, refresh_tokens, user_addresses~~ | 02 done; addresses 06 done |
| Restaurants | ~~restaurants, restaurant_staff, restaurant_operating_hours, restaurant_categories, cuisines, restaurant_cuisines~~ | 03 done |
| Menus | ~~food_categories, menu_items, menu_item_variants, menu_item_addons, menu_item_addon_groups, inventory~~ | 04 done |
| Orders | ~~carts, cart_items~~, ~~orders, order_items, order_status_history~~ | carts 06 done; orders 07 done |
| Payments | ~~payments, payment_webhook_events, refunds~~ | 07 done |
| Delivery | ~~delivery_partners, deliveries, delivery_offers, delivery_status_history, delivery_locations~~ | 09 done |
| Engagement | ~~coupons~~, coupon_redemptions, ~~favourites~~, reviews, ~~notifications~~ | coupons and favourites 06 done; usage is counted on `coupons` in 07, so `coupon_redemptions` is not needed yet; notifications 10 done; reviews 11 |
| Administration | platform_settings, restaurant_commissions, audit_logs | 11 |

## Common commands

```bash
alembic upgrade head                          # apply migrations
alembic downgrade -1                          # roll back one revision
alembic revision --autogenerate -m "message"  # generate from model changes
alembic current                               # show applied revision
```
