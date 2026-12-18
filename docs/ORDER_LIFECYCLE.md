# Order Lifecycle

**Status: not implemented. Planned for Phase 07.**

Planned happy path (from [masterprompt.md](masterprompt.md) §8):

```
PENDING_PAYMENT → PLACED → CONFIRMED → PREPARING → READY_FOR_PICKUP
  → PICKED_UP → OUT_FOR_DELIVERY → DELIVERED
```

Terminal or exceptional states: `PAYMENT_FAILED`, `CANCELLED`, `REJECTED`, `REFUND_PENDING`, `REFUNDED`.

Principles:

- Transitions are validated in the backend. Not every state can reach every other state.
- Every transition is appended to `order_status_history`.
- Critical transitions run in database transactions with concurrency control, to prevent duplicate orders and inconsistent states.

This document will be replaced with the transition table and implementation details in Phase 07.
