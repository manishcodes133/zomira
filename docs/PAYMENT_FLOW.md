# Payment Flow

**Status: not implemented. Planned for Phase 07.**

Planned design (from [masterprompt.md](masterprompt.md) §9):

- Razorpay is used in test mode first. Payments sit behind a provider abstraction so other providers can be added later.
- The backend creates the Razorpay order and returns only the checkout fields the client needs.
- The backend verifies the payment signature.
- Webhook signatures are verified, and duplicate events are handled idempotently via `payment_webhook_events`.
- An order is marked paid only by backend verification. A success message from the frontend is never enough.
- Refunds run through a refund workflow with its own status tracking.
- Card numbers, CVV and other sensitive credentials are never stored.
- Cash on delivery is supported where configured, with its own validation rules.

This document will be replaced with the implemented flow in Phase 07.
