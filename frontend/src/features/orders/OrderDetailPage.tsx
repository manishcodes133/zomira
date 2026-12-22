import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { openRazorpayCheckout } from '@/features/checkout/razorpayCheckout'
import { OrderStatusBadge } from '@/features/orders/components/OrderStatus'
import { PROGRESS, statusLabel } from '@/features/orders/status'
import { useCancelOrder, useOrder, useStartPaymentAttempt, useVerifyPayment } from '@/features/orders/useOrders'
import { FoodTypeMarker } from '@/features/discovery/components/FoodTypeMarker'
import { useRealtimeTopic } from '@/features/realtime/useRealtimeTopic'
import { getErrorMessage } from '@/services/apiClient'
import type { OrderDetail } from '@/types/orders'
import { formatRupees } from '@/utils/money'

/** One order at /orders/:id. Status, payment and refund progress are read from the server, never inferred here. */
export default function OrderDetailPage() {
  const { id } = useParams()
  const order = useOrder(id)

  if (order.isPending) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-10" aria-busy="true" aria-label="Loading order">
        <div className="h-8 w-1/2 animate-pulse rounded bg-secondary/10" />
        <div className="h-48 animate-pulse rounded-card bg-secondary/5" />
      </div>
    )
  }

  if (order.isError) {
    return (
      <section className="mx-auto flex max-w-md flex-col items-center gap-3 px-4 py-24 text-center">
        <p role="alert" className="text-error">
          {getErrorMessage(order.error)}
        </p>
        <Link to="/orders" className="font-semibold text-primary-dark underline underline-offset-4">
          Back to your orders
        </Link>
      </section>
    )
  }

  return <OrderView order={order.data} />
}

function OrderView({ order }: { order: OrderDetail }) {
  const startPayment = useStartPaymentAttempt()
  const verifyPayment = useVerifyPayment()
  const cancel = useCancelOrder()
  const [paymentError, setPaymentError] = useState<string | null>(null)
  const [confirmingCancel, setConfirmingCancel] = useState(false)
  const [locationSharedAt, setLocationSharedAt] = useState<string | null>(null)
  // Live tracking: the partner's location pings arrive while this order is with them.
  useRealtimeTopic(`order:${order.id}`, (event) => {
    if (event.type === 'delivery.location') setLocationSharedAt(event.at ?? new Date().toISOString())
  })
  const [cancelError, setCancelError] = useState<string | null>(null)

  const payNow = async () => {
    setPaymentError(null)
    try {
      const checkout = await startPayment.mutateAsync(order.id)
      await openRazorpayCheckout(checkout, {
        onSuccess: (response) => {
          verifyPayment.mutate(
            { id: order.id, input: response },
            { onError: (error) => setPaymentError(getErrorMessage(error)) },
          )
        },
        onDismiss: () => undefined,
        onFailure: (message) => setPaymentError(message),
      })
    } catch (error) {
      setPaymentError(getErrorMessage(error))
    }
  }

  const cancelOrder = () => {
    setCancelError(null)
    cancel.mutate(
      { id: order.id },
      {
        onSuccess: () => setConfirmingCancel(false),
        onError: (error) => setCancelError(getErrorMessage(error)),
      },
    )
  }

  const closed = !PROGRESS.includes(order.status)
  const stepIndex = PROGRESS.indexOf(order.status)

  return (
    <section className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-10 sm:px-6">
      <header className="flex flex-col gap-2">
        <Link to="/orders" className="w-fit text-sm font-semibold text-primary-dark hover:underline">
          ← All orders
        </Link>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">{order.order_number}</p>
            <h1 className="mt-1 text-3xl font-extrabold tracking-tight">{order.restaurant_name}</h1>
          </div>
          <OrderStatusBadge status={order.status} />
        </div>
      </header>

      {order.status === 'out_for_delivery' && (
        <p role="status" className="rounded-card border border-primary/30 bg-primary/5 p-4 text-sm">
          Your order is on its way.
          {locationSharedAt
            ? ` Your delivery partner last shared their location at ${new Date(locationSharedAt).toLocaleTimeString('en-IN', { timeStyle: 'short' })}.`
            : ' Live location appears here once your partner shares it.'}
        </p>
      )}

      {order.status === 'pending_payment' && (
        <div role="status" className="flex flex-col gap-3 rounded-card border border-warning/40 bg-warning/10 p-5">
          <p className="font-semibold">Complete your payment to send this order to the restaurant.</p>
          {order.can_retry_payment ? (
            <>
              <p className="text-sm text-muted">
                Pay before {order.pending_expires_at && new Date(order.pending_expires_at).toLocaleTimeString('en-IN', { timeStyle: 'short' })}, or the order closes and nothing is charged.
              </p>
              <button
                type="button"
                onClick={() => void payNow()}
                disabled={startPayment.isPending || verifyPayment.isPending}
                className="w-fit rounded-lg bg-primary px-5 py-3 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
              >
                {startPayment.isPending ? 'Preparing payment…' : 'Pay now'}
              </button>
            </>
          ) : (
            <p className="text-sm text-muted">The payment window has closed for this order.</p>
          )}
          {verifyPayment.isPending && <p className="text-sm text-muted">Confirming your payment…</p>}
          {paymentError && (
            <p role="alert" className="text-sm text-error">
              {paymentError}
            </p>
          )}
        </div>
      )}

      {!closed && (
        <ol aria-label="Order progress" className="grid grid-cols-7 gap-1 text-center text-[11px] font-semibold text-muted">
          {PROGRESS.map((step, index) => (
            <li key={step} className={index <= stepIndex ? 'text-primary-dark' : ''}>
              <span
                className={`mx-auto mb-1.5 block h-1.5 rounded-full ${index <= stepIndex ? 'bg-primary' : 'bg-secondary/15'}`}
              />
              {statusLabel(step)}
            </li>
          ))}
        </ol>
      )}

      {order.status === 'rejected' || order.status === 'cancelled' || order.status === 'refund_pending' || order.status === 'refunded' ? (
        <p className="rounded-card bg-secondary/5 px-4 py-3 text-sm">
          {order.cancellation_reason ?? 'This order was closed.'}
          {order.refunds.length > 0 && ` Refund of ${formatRupees(order.refunds[0].amount)}: ${order.refunds[0].status === 'processed' ? 'completed' : 'in progress'}.`}
        </p>
      ) : null}

      <div className="grid gap-6 md:grid-cols-[1fr_260px]">
        <section aria-labelledby="items-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
          <h2 id="items-heading" className="text-lg font-bold">
            Items
          </h2>
          <ul className="flex flex-col gap-3 text-sm">
            {order.items.map((item) => (
              <li key={item.id} className="flex justify-between gap-3">
                <div>
                  <span className="flex items-center gap-2">
                    <FoodTypeMarker foodType={item.food_type} />
                    {item.quantity} × {item.name}
                    {item.variant_name ? ` (${item.variant_name})` : ''}
                  </span>
                  {item.addons.length > 0 && (
                    <span className="block pl-6 text-xs text-muted">{item.addons.map((addon) => addon.name).join(', ')}</span>
                  )}
                </div>
                <span className="font-semibold">{formatRupees(item.line_total)}</span>
              </li>
            ))}
          </ul>
          <dl className="mt-2 flex flex-col gap-1.5 border-t border-secondary/10 pt-3 text-sm">
            <Row label="Item total" value={formatRupees(order.totals.subtotal)} />
            {Number(order.totals.discount) > 0 && <Row label={`Discount${order.coupon_code ? ` (${order.coupon_code})` : ''}`} value={`−${formatRupees(order.totals.discount)}`} />}
            <Row label={`GST (${order.totals.tax_percent}% on food)`} value={formatRupees(order.totals.tax)} />
            <Row label="Delivery fee" value={Number(order.totals.delivery_fee) === 0 ? 'Free' : formatRupees(order.totals.delivery_fee)} />
            <div className="flex justify-between border-t border-secondary/10 pt-2 text-base font-bold">
              <dt>Total</dt>
              <dd>{formatRupees(order.totals.total)}</dd>
            </div>
          </dl>
        </section>

        <aside className="flex flex-col gap-5">
          <section aria-labelledby="deliver-heading" className="flex flex-col gap-1.5 rounded-card border border-secondary/10 bg-surface p-5 text-sm">
            <h2 id="deliver-heading" className="text-lg font-bold">
              Delivery
            </h2>
            <p className="font-semibold">{order.address.recipient_name}</p>
            <p className="text-muted">
              {[order.address.line1, order.address.line2, order.address.landmark, order.address.city, order.address.state, order.address.postal_code]
                .filter(Boolean)
                .join(', ')}
            </p>
          </section>

          <section aria-labelledby="payment-heading" className="flex flex-col gap-1.5 rounded-card border border-secondary/10 bg-surface p-5 text-sm">
            <h2 id="payment-heading" className="text-lg font-bold">
              Payment
            </h2>
            <p>{order.payment_method === 'cod' ? 'Cash on delivery' : 'Paid online'}</p>
            <p className="text-muted">{paymentStatusText(order)}</p>
          </section>
        </aside>
      </div>

      {order.can_cancel && (
        <section aria-labelledby="cancel-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
          <h2 id="cancel-heading" className="text-lg font-bold">
            Cancel order
          </h2>
          <p className="text-sm text-muted">
            {order.payment_method === 'cod'
              ? 'You can cancel until the restaurant accepts the order.'
              : 'You can cancel until the restaurant accepts the order. Your payment will be refunded to your original method.'}
          </p>
          {confirmingCancel ? (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={cancelOrder}
                disabled={cancel.isPending}
                className="rounded-lg bg-error px-4 py-2.5 font-semibold text-white disabled:opacity-60"
              >
                {cancel.isPending ? 'Cancelling…' : 'Yes, cancel this order'}
              </button>
              <button
                type="button"
                onClick={() => setConfirmingCancel(false)}
                className="rounded-lg border border-secondary/20 px-4 py-2.5 font-semibold hover:bg-background"
              >
                Keep order
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setConfirmingCancel(true)}
              className="w-fit rounded-lg border border-error/40 px-4 py-2.5 font-semibold text-error hover:bg-error/5"
            >
              Cancel order
            </button>
          )}
          {cancelError && (
            <p role="alert" className="text-sm text-error">
              {cancelError}
            </p>
          )}
        </section>
      )}

      <section aria-labelledby="history-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
        <h2 id="history-heading" className="text-lg font-bold">
          Order history
        </h2>
        <ol className="flex flex-col gap-2 text-sm">
          {order.history.map((event, index) => (
            <li key={`${event.to_status}-${index}`} className="flex flex-wrap justify-between gap-2">
              <span className="font-semibold">{statusLabel(event.to_status)}</span>
              <span className="text-muted">
                {new Date(event.created_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}
              </span>
              {event.note && <span className="w-full text-xs text-muted">{event.note}</span>}
            </li>
          ))}
        </ol>
      </section>
    </section>
  )
}

function paymentStatusText(order: OrderDetail): string {
  switch (order.payment_status) {
    case 'cod_due':
      return `Pay ${formatRupees(order.total)} in cash when your order arrives.`
    case 'paid':
      return 'Payment received.'
    case 'pending':
      return 'Waiting for payment.'
    case 'refund_pending':
      return 'Refund requested.'
    case 'refunded':
      return 'Refunded.'
    default:
      return 'No payment was taken.'
  }
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-muted">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  )
}
