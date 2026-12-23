# Product Requirements (Summary)

**Product**: ZOMIRA, a multi-restaurant food ordering and delivery platform for India.
**Tagline**: Cravings Deserve Better.
**Currency / language**: INR (₹) / English.

The complete functional specification is [masterprompt.md](masterprompt.md) (sections 4, 8, 10–12). This page tracks scope and status against it.

## Four applications

| Application | Audience | Scope summary |
| --- | --- | --- |
| Customer | Diners | Discovery, search and filters, cart, checkout, Razorpay or COD, live tracking, order history, reviews, favourites |
| Restaurant dashboard | Restaurant owners and staff | Registration with admin approval, menu and inventory, order acceptance and preparation, analytics |
| Delivery partner | Riders | Registration with admin approval, availability, assignments, live location, earnings |
| Super admin | Platform operators | Approvals, users, coupons, commissions, payments, refunds, audit logs, analytics |

## Status by phase

| Phase | Scope | Status |
| --- | --- | --- |
| 01 | Project foundation: repo, frontend and backend skeletons, PostgreSQL, Compose, config, Alembic, health endpoints | **Complete** |
| 02 | Authentication and authorization: register, login, logout, refresh rotation, roles and permissions, profiles, protected routes | **Complete** |
| 03 | Restaurant management: registration as draft, submission and admin approval, profiles, operating hours, categories and cuisines, staff invitations, audit log | **Complete** (see limitations below) |
| 04 | Menu management: categories, dishes, variants, add-ons, images in S3-compatible storage, availability, stock | **Complete** (see limitations below) |
| 05 | Customer experience: homepage, search and filters, restaurant page with menu, favourites | **Complete** (see limitations below) |
| 06 | Cart and checkout: cart, cart validation, address management, coupons, pricing engine, taxes, delivery fees, checkout summary | **Complete** (see limitations below) |
| 07 | Orders and payments: order creation from the cart, order state machine and history, Razorpay (orders, verification, webhooks, refunds), cash on delivery, restaurant accept and reject | **Complete** (see limitations below) |
| 08 | Restaurant dashboard: live order queue with accept, reject, preparation steps and delay notes; menu administration (Phase 04); analytics summary | **Complete** (see limitations below) |
| 09 | Delivery management: partner applications and admin approval, online/offline availability, location sharing, rule-based offers with timeouts and declines, pickup, delivery, cash on delivery collection, delivery history | **Complete** (see limitations below) |
| 10 | Real-time and notifications: authenticated WebSocket for order status, restaurant orders, delivery offers and live partner location; stored notifications; background worker for expiry, offers and email; Redis pub/sub for several processes | **Complete** (see limitations below) |
| 11 | Super admin: platform dashboard with revenue and commission, restaurant approvals (Phase 03 queue), user suspension, delivery partner review, coupons, commissions, order and payment monitor, audit log | **Complete** (see limitations below) |
| 12 | Production readiness: production settings that refuse development values, request ids and security headers, JSON logs, Redis in the readiness probe, non-root multi-stage images, Nginx serving the app and proxying `/api` and WebSockets, production Compose file, CI, deployment runbook | **Complete in code** (see limitations below). The AWS account, domain, TLS and live credentials are set up by the operator. |

## Known limits after Phase 12

- Rate limiting is not implemented. Sign-in and registration can be attempted without a limit per IP or account. This was planned with Redis in [AUTHENTICATION.md](AUTHENTICATION.md) and is the most important open item.
- Monitoring is limited to the health probes and JSON logs. There are no metrics, traces or error tracking, and no alerts. Choose a log collector and a metrics or error service before relying on the system in production.
- The production stack was checked on one machine with placeholder values, not with real SMTP, S3 or Razorpay accounts. Email, media upload and online payment still need a test in the real environment.
- AWS provisioning, the domain, TLS certificate and live credentials are not set up in the repository. [DEPLOYMENT.md](DEPLOYMENT.md#production) lists the steps. The stack runs on one host. Images are built on the server, not pulled from a registry.
- CI builds the production images but does not deploy them.

## Known limits after Phase 11

- Customer complaints are not implemented. There is no model or endpoint for them yet.
- Refunds and payments are view-only in the admin area. Failed refunds cannot be retried and no manual refund can be issued from the admin screens.
- The default commission is a placeholder of 0% until finance confirms the rate. Each restaurant can have its own override.
- Dashboard figures are computed when requested. They are not cached or pre-aggregated, so very large date windows may be slow.
- Customer management is limited to listing, suspending and reactivating accounts. Profile edits by admins are not available.
- Suspending a user revokes their refresh tokens and blocks sign-in. Access tokens already issued stop working at the next request, because the account is re-checked on every call.

## Known limits after Phase 10

- Live tracking shows that the partner shared their location and when. It does not draw a map. Maps need a provider choice and a key, and the location is not stored for customers.
- Push notifications to phones are not implemented. Only the browser (socket and notification list) and email are.
- Email is sent only for the messages marked for it. There is no unsubscribe or preference page, and no templates beyond the notification text.
- The Redis bus is implemented, but this repository's tests run on the in-process bus. Run the Redis path once against a real Redis (`REALTIME_BACKEND=redis`) before relying on it with several processes.
- Each socket holds one subscription per topic on the Redis bus. Many connections need the Redis connection limits raised and load-tested.
- The worker runs jobs every `WORKER_INTERVAL_SECONDS`. Offers are checked on that schedule as well as when partners call the API, so an offer can run up to one interval past its deadline.

## Known limits after Phase 09

- Offers expire and move on when a partner calls the API. Nothing runs in the background yet, so an offer nobody touches stays open past its deadline until someone calls. A background job arrives in Phase 10.
- Distances use the straight-line (haversine) fallback, not road distance. It is configured by `DISTANCE_PROVIDER`. Only `haversine` is implemented. A road-distance provider (for example Google Maps) can be added behind the same interface.
- Earnings are not calculated. There is no payout model, commission or settlement. The stats show deliveries and cash collected.
- Location is stored as sent. Each share is a row in `delivery_locations`, with no thinning or retention rule yet. The partner page shares location only when the partner presses the button.
- There is no admin screen for partner applications. Approval, rejection and suspension are API-only (`/api/admin/delivery-partners`) until Phase 11.
- Customers do not see live tracking. The order shows its status, and the delivery detail is visible only to the partner.
- Cash on delivery is trusted: the partner confirms the cash was collected. There is no reconciliation against what the restaurant or the company receives.

## Known limits after Phase 08

- The live queue refreshes every 15 seconds. New orders do not push to the screen until WebSockets arrive in Phase 10.
- Preparation delays are advisory. They are shown to the customer, but they do not move the promised time or change payment.
- The dashboard covers revenue, status counts, acceptance time, top dishes and daily totals. It has no per-dish or per-hour breakdowns, no export and no comparison with earlier periods.
- Menu administration is the Phase 04 menu screens, linked from the restaurant page. The dashboard does not repeat it.
- Staff with the `restaurant:view` permission can accept, reject and advance orders. There is no separate kitchen role yet.

## Known limits after Phase 07

- Razorpay is implemented and tested against a fake gateway. It has not been run against live Razorpay test keys in this repository. Run it once with test keys before relying on it. See [PAYMENT_FLOW.md](PAYMENT_FLOW.md).
- Delivery steps (picked up, out for delivery, delivered) exist in the state machine but have no endpoints. Delivery partners, assignment and cash collection arrive in Phase 09. Cash orders stay `cod_due` until then.
- The restaurant dashboard has API endpoints for the order queue and status changes, but no UI. Phase 08 builds it.
- Restaurant-side cancellation after acceptance, delivery assignment failure, partner cancellation and preparation delays are not implemented (Phase 09 and 10).
- An unpaid online order is closed after 15 minutes. The check runs when a customer places, lists or opens an order. A background job arrives in Phase 10.
- Refunds are full-amount only. A failed refund stays `refund_pending` for manual follow-up.
- Coupon limits count orders, not customers. A customer can use a limited coupon more than once while the total stays under the limit.
- Customers see Cash on delivery and Pay online in checkout. The server refuses cash orders above `COD_MAX_AMOUNT` or when online payment is not configured, and the checkout shows that message. The quote does not yet say which methods are available.
- Order numbers are random, not sequential. A collision would fail placement with a server error. The chance is negligible at current volumes, but it is not retried.

## Known limits after Phase 06

- Checkout is priced by the server, and the order is created from the same pricing. Placement and payment are in Phase 07.
- The tax rate (GST 5% on food), delivery fee (₹40) and free-delivery threshold (₹500) are placeholders in settings. They are not confirmed tax or commercial terms.
- Delivery fees are flat. There is no distance or map calculation.
- Addresses are saved as typed. There is no delivery-area check, no geocoding and no map pin.
- Coupons have no admin screens or API until Phase 11. Test and seed coupons are created directly in the database. Usage limits (`usage_limit`) are enforced when orders are placed.
- A customer has one cart, and it holds dishes from one restaurant. Multi-restaurant carts are not supported.
- Cart prices are recalculated on every read. The customer sees a changed price, but nothing warns them before checkout that it changed.
- Deleting a dish, size or add-on from the menu changes existing carts without notice. Lines for deleted dishes or sizes disappear. Lines that lost an add-on are flagged as needing review.
- Customers cannot yet reorder a previous purchase.

## Known limits after Phase 05

- No ratings or reviews, so there are no "top rated" sections and no rating sort.
- No location selector, maps or distance sorting. Restaurants show their city only.
- Restaurant logo and cover images are not built. Restaurant cards show a branded initial tile instead of a photo. Dish photos appear where a dish has one.
- Recommended dishes are not built.
- Search is a case-insensitive substring match, not full-text search. It has no typo tolerance and no relevance ranking.
- "Open now" uses the restaurant's hours in Asia/Kolkata and its accepting-orders switch. It has no holiday calendar and no overnight hours.
- "Has veg" means the restaurant has at least one available vegetarian dish, not that the whole menu is vegetarian.
- Favourites reuse the `profile:read` permission. No separate permission code was added.
- Listings paginate by offset. Very deep pages are slower than keyset pagination would be.
- Restaurant pages show variants and add-ons read-only. Customers cannot add dishes to a cart until Phase 06.

## Known limits after Phase 04

- Images are stored as uploaded. There is no resizing or re-encoding yet, so a large photo is served at its original size.
- Restaurant logo and cover images are not implemented yet, only dish photos.
- The S3 storage backend is tested against an in-process S3 mock (moto), not a live bucket. Run one end-to-end upload against your real bucket before production.
- Local storage (`STORAGE_BACKEND=local`) is for development only. It does not work across several API instances.
- Stock is set manually by the restaurant. Orders reserve it when placed and give it back when cancelled, rejected or unpaid (Phase 07).
- The menu tree is returned in full, without pagination.
- Overnight opening hours (closing after midnight) are not supported.
- Ownership transfer is not supported.
- Team management and the catalog are available through the API only. The dashboard screens are not built yet.
- Restaurant detail pages do not sync unsaved edits across sections. Saving one section reloads the profile form from the server.
- Inviting a team member returns `404` for an unregistered email, so the response reveals whether an address has an account. This is accepted and every invite is audited.

## Out of scope for Phase 01

Business features listed above, email and SMS, payment integrations, maps, object storage, and Celery workers. Each is introduced in the phase that needs it.
