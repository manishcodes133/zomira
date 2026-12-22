# Order Lifecycle

**Status: implemented through Phase 09.** Placement, payment, cancellation, restaurant acceptance and preparation, refunds, and the delivery steps. Marking an order `ready_for_pickup` creates its delivery and offers it to a partner (see [API.md](API.md#delivery)).

The rules live in `app/modules/orders/state_machine.py` as a table. Each allowed move names the actors that may request it. Anything not in the table is refused with `409 invalid_transition`. The table is unit-tested in `tests/test_order_state_machine.py`.

## Statuses

| Status | Meaning |
| --- | --- |
| `pending_payment` | Placed for online payment. Waiting for the gateway to confirm. |
| `placed` | Paid (online) or to be paid on delivery (cash). Waiting for the restaurant. |
| `confirmed` | The restaurant accepted the order. |
| `preparing` | Being cooked. |
| `ready_for_pickup` | Ready for a delivery partner. |
| `picked_up` | A delivery partner has collected the order from the restaurant. |
| `out_for_delivery` | On the way to the customer. |
| `delivered` | Handed to the customer. Final. For cash orders, the partner confirms the cash was collected. |
| `payment_failed` | Not paid before the payment window closed. Final. |
| `cancelled` | Cancelled by the customer before the restaurant accepted. |
| `rejected` | Declined by the restaurant. |
| `refund_pending` | Money is being returned through the gateway. |
| `refunded` | Refund confirmed by the gateway. Final. |

## Transitions

| From | To | Requested by |
| --- | --- | --- |
| (new) | `pending_payment` | Customer, on placing an online order |
| (new) | `placed` | Customer, on placing a cash order |
| `pending_payment` | `placed` | Payment (verified checkout or `payment.captured` webhook) |
| `pending_payment` | `payment_failed` | System, when the payment window closes |
| `pending_payment` | `cancelled` | Customer |
| `placed` | `confirmed` | Restaurant |
| `placed` | `rejected` | Restaurant (cash orders only) |
| `placed` | `cancelled` | Customer (cash orders only) |
| `placed` | `refund_pending` | Restaurant reject or customer cancel, for paid online orders |
| `confirmed` | `preparing` | Restaurant |
| `preparing` | `ready_for_pickup` | Restaurant |
| `ready_for_pickup` | `picked_up` | Delivery partner (pickup) |
| `picked_up` | `out_for_delivery` | Delivery partner (start) |
| `out_for_delivery` | `delivered` | Delivery partner (complete) |
| `payment_failed`, `cancelled`, `rejected` | `refund_pending` | Payment. A payment that arrives after the order closed is refunded. |
| `refund_pending` | `refunded` | Payment. The gateway confirms the refund. |

Restaurant acceptance is the point of no return for the customer: after `confirmed`, the customer cannot cancel.

## Side effects

Each change is written to `order_status_history` in the same transaction as the change: who asked, from which status, to which status, and an optional note.

- **Stock.** Stock is reserved when the order is placed. Moving into `payment_failed`, `cancelled`, `rejected` or `refund_pending` returns it, once (`orders.stock_released` guards against a second release). Untracked dishes (no stock number) are never limited.
- **Coupons.** A coupon with a usage limit is counted when the order is placed and given back in the same cases.
- **Cart.** The cart is emptied when the order is placed, not when it is paid. An unpaid order does not block the customer's cart.

## Concurrency

- Every status change takes a row lock on the order first (`SELECT ... FOR UPDATE`). Two requests cannot both move the same order.
- Placement locks the cart first. A repeated request (same `client_request_id`) waits for the first and then returns the order it created.
- Stock rows are locked in id order, so two orders for the same dishes cannot deadlock.
- Coupon counts change with one conditional `UPDATE`, so the limit holds under concurrency.
- Webhook events are stored once by their event id. A redelivered event is ignored.

## Payment window

An online order is open for `PAYMENT_TIMEOUT_MINUTES` (default 15) from placement. After that it closes as `payment_failed` and its stock returns. The check runs whenever a customer places, lists or opens an order. A background job will run it on a timer in Phase 10. Until then, an unpaid order keeps its stock until a customer next touches the order system.
