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
| 04 | Menu management | Not started |
| 05 | Customer experience | Not started |
| 06 | Cart and checkout | Not started |
| 07 | Orders and payments | Not started |
| 08 | Restaurant dashboard | Not started |
| 09 | Delivery management | Not started |
| 10 | Real-time and notifications | Not started |
| 11 | Super admin | Not started |
| 12 | Production readiness | Not started |

## Known limits after Phase 03

- No public restaurant listing or search. That arrives in Phase 05.
- No image upload. Images need object storage, introduced in Phase 04.
- Overnight opening hours (closing after midnight) are not supported.
- Ownership transfer is not supported.
- Team management and the catalog are available through the API only. The dashboard screens are not built yet.
- Restaurant detail pages do not sync unsaved edits across sections. Saving one section reloads the profile form from the server.
- Inviting a team member returns `404` for an unregistered email, so the response reveals whether an address has an account. This is accepted and every invite is audited.

## Out of scope for Phase 01

Business features listed above, email and SMS, payment integrations, maps, object storage, and Celery workers. Each is introduced in the phase that needs it.
