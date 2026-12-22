# Payment Flow

**Status: implemented through Phase 09**, in Razorpay test mode first. Payments sit behind a provider abstraction (`app/integrations/payments/`). Only Razorpay is implemented.

## Principle

An order becomes paid only when the backend has confirmed the payment with Razorpay. The browser's success message is not enough. Two independent routes confirm payment, and either one is enough:

1. **Verification.** After Razorpay Checkout closes successfully, the browser sends `razorpay_order_id`, `razorpay_payment_id` and `razorpay_signature` to `POST /api/orders/{id}/payments/razorpay/verify`. The backend checks the signature (HMAC-SHA256 of `order_id|payment_id` with the key secret), fetches the payment from Razorpay, and checks the order, the amount and the captured status. If the payment is only authorised, the backend captures it.
2. **Webhook.** Razorpay sends `payment.captured` to `POST /api/payments/razorpay/webhook`. The backend checks the signature of the raw body with the webhook secret, stores the event once, and applies the same rules.

Both routes lock the order and are idempotent, so the order is marked paid once even if both arrive.

## Flow

```
Customer            Browser                 Backend                      Razorpay
   |  Place order  ->  POST /api/orders  ->  lock cart, price, reserve stock,
   |                                         save order (pending_payment),
   |                                         POST /v1/orders  ------------->  order_id
   |                   <- { order, checkout }
   |                   open Checkout(order_id) ---------------------------->  pays
   |                   <- handler(payment_id, signature)
   |                   POST .../verify  ->  check signature, GET /v1/payments/{id}
   |                                         (amount, order, captured)  ---->  status
   |                                         order -> placed (paid)
```

`checkout` returned by placement contains `key_id` (public), `provider_order_id`, `amount_paise`, `currency` and a description. It never contains the key secret.

## Attempts and failures

- Each attempt is a row in `payments`. A failed attempt does not close the order. The customer can try again from the order page (`POST /api/orders/{id}/payment-attempts`) until the payment window closes (15 minutes by default).
- `payment.failed` marks the attempt failed and stores Razorpay's `error_description` as the reason.
- If the window closes, the order becomes `payment_failed` and its stock returns (see [ORDER_LIFECYCLE.md](ORDER_LIFECYCLE.md)).
- A payment that succeeds after the order was closed is refunded automatically, because its food is no longer reserved.

## Refunds

Cancelling or rejecting a paid order sets it to `refund_pending`, and the backend calls `POST /v1/payments/{id}/refund` for the full amount. Razorpay confirms asynchronously:

- `refund.processed`: the refund is marked processed, the attempt becomes `refunded`, and the order becomes `refunded`.
- `refund.failed`: the refund is marked failed with the reason. The order stays `refund_pending` for manual follow-up. Partial refunds and retries are not implemented.

If the refund is confirmed synchronously, the order is refunded in the same request.

## Cash on delivery

- Offered only when `COD_ENABLED=true` and the order total is at most `COD_MAX_AMOUNT` (default ₹2,000). Otherwise placement returns `422 cod_unavailable`.
- The order is `placed` at once with `payment_status = cod_due`. Nothing is taken online.
- When the partner marks the delivery complete, they must confirm the cash was collected (`cash_collected: true`). Otherwise the request is refused with `422 cash_not_collected`. A confirmed delivery records `cod_collected_at`, sets the order's `payment_status` to `paid` and the attempt to `paid`. Nothing is refunded or reconciled by this step.

## Webhook setup

In the Razorpay dashboard (test mode first), add a webhook:

- URL: `https://<your-host>/api/payments/razorpay/webhook`
- Secret: the value you set as `RAZORPAY_WEBHOOK_SECRET`
- Events: `payment.captured`, `payment.failed`, `refund.processed`, `refund.failed`

Razorpay retries an event that gets a non-2xx response. The backend returns `409 webhook_retry` when an event refers to an order or refund it has not saved yet, so the event is retried after the save.

## Configuration

| Variable | Purpose |
| --- | --- |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | API credentials. Both must be set for online payment. Online payment is hidden (`503`) without them. |
| `RAZORPAY_WEBHOOK_SECRET` | Verifies webhook signatures. Webhooks return `503` without it. |
| `RAZORPAY_API_BASE_URL` | Defaults to `https://api.razorpay.com/v1`. |
| `COD_ENABLED`, `COD_MAX_AMOUNT` | Cash on delivery switch and limit. |
| `PAYMENT_TIMEOUT_MINUTES` | How long an online order waits for payment (5–120, default 15). |

Use test-mode keys outside production. Never commit keys. Card numbers, CVV and similar data never reach this server: Razorpay Checkout handles them in the browser, and the backend stores only identifiers, amounts and statuses.

## Not implemented yet

- Live-mode verification. The code is tested against a fake gateway. Run it once in Razorpay test mode before relying on it.
- Partial refunds, and retrying a failed refund.
- Payment method and card details on receipts.
- Settlement reports and reconciliation.
