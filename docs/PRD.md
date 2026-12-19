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
| 07 | Orders and payments | Not started |
| 08 | Restaurant dashboard | Not started |
| 09 | Delivery management | Not started |
| 10 | Real-time and notifications | Not started |
| 11 | Super admin | Not started |
| 12 | Production readiness | Not started |

## Known limits after Phase 06

- Checkout prices the order and stops there. Nothing is placed, paid or saved. Order creation and payment arrive in Phase 07.
- The tax rate (GST 5% on food), delivery fee (₹40) and free-delivery threshold (₹500) are placeholders in settings. They are not confirmed tax or commercial terms.
- Delivery fees are flat. There is no distance or map calculation.
- Addresses are saved as typed. There is no delivery-area check, no geocoding and no map pin.
- Coupons have no admin screens or API until Phase 11. Test and seed coupons are created directly in the database. Their usage limits are enforced when orders are placed (Phase 07).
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
- Stock is set manually. Orders do not decrement it until Phase 07.
- The menu tree is returned in full, without pagination.
- Overnight opening hours (closing after midnight) are not supported.
- Ownership transfer is not supported.
- Team management and the catalog are available through the API only. The dashboard screens are not built yet.
- Restaurant detail pages do not sync unsaved edits across sections. Saving one section reloads the profile form from the server.
- Inviting a team member returns `404` for an unregistered email, so the response reveals whether an address has an account. This is accepted and every invite is audited.

## Out of scope for Phase 01

Business features listed above, email and SMS, payment integrations, maps, object storage, and Celery workers. Each is introduced in the phase that needs it.
