import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import type { OrderDetail, RestaurantOrderTarget } from '@/types/orders'
import { formatRupees } from '@/utils/money'

interface Props {
  order: OrderDetail
  pending: boolean
  error: unknown
  onAction: (to: RestaurantOrderTarget, reason?: string) => void
  onDelay: (minutes: number) => void
}

/** One order in the kitchen queue. Only the next valid steps for its status are offered. */
export function OrderCard({ order, pending, error, onAction, onDelay }: Props) {
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')

  const placedAt = new Date(order.created_at).toLocaleTimeString('en-IN', { timeStyle: 'short' })

  return (
    <article aria-label={`Order ${order.order_number}`} className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-bold">{order.order_number}</p>
          <p className="text-xs text-muted">
            Placed {placedAt} · {order.payment_method === 'cod' ? `Cash ${formatRupees(order.total)}` : 'Paid online'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {order.prep_delay_minutes > 0 && (
            <span className="rounded-full bg-warning/15 px-2.5 py-1 text-xs font-semibold text-warning">
              +{order.prep_delay_minutes} min
            </span>
          )}
          <span className="text-sm font-semibold text-secondary">{formatRupees(order.total)}</span>
        </div>
      </header>

      <>
          <ul className="flex flex-col gap-1 text-sm">
            {order.items.map((item) => (
              <li key={item.id}>
                <span className="font-semibold">{item.quantity} ×</span> {item.name}
                {item.variant_name ? ` (${item.variant_name})` : ''}
                {item.addons.length > 0 && <span className="text-muted"> + {item.addons.map((addon) => addon.name).join(', ')}</span>}
              </li>
            ))}
          </ul>
          <p className="text-sm text-muted">
            {order.address.recipient_name} · <a className="underline" href={`tel:${order.address.phone}`}>{order.address.phone}</a>
            <br />
            {[order.address.line1, order.address.landmark, order.address.city].filter(Boolean).join(', ')}
          </p>
      </>

      {error ? (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(error)}
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2">
        {order.status === 'placed' && !rejecting && (
          <>
            <button type="button" disabled={pending} onClick={() => onAction('confirmed')} className="rounded-lg bg-success px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
              Accept
            </button>
            <button type="button" disabled={pending} onClick={() => setRejecting(true)} className="rounded-lg border border-error/40 px-4 py-2 text-sm font-semibold text-error disabled:opacity-60">
              Reject
            </button>
          </>
        )}
        {order.status === 'placed' && rejecting && (
          <form
            className="flex w-full flex-col gap-2 sm:flex-row"
            onSubmit={(event) => {
              event.preventDefault()
              onAction('rejected', reason.trim() || 'Rejected by the restaurant.')
            }}
          >
            <label className="sr-only" htmlFor={`reason-${order.id}`}>
              Reason for rejecting
            </label>
            <input
              id={`reason-${order.id}`}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              maxLength={200}
              placeholder="Reason (shown to the customer)"
              className="min-w-0 flex-1 rounded-lg border border-secondary/20 bg-surface px-3 py-2 text-sm"
            />
            <div className="flex gap-2">
              <button type="submit" disabled={pending} className="rounded-lg bg-error px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
                Confirm reject
              </button>
              <button type="button" onClick={() => setRejecting(false)} className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold">
                Back
              </button>
            </div>
          </form>
        )}
        {order.status === 'confirmed' && (
          <button type="button" disabled={pending} onClick={() => onAction('preparing')} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
            Start preparing
          </button>
        )}
        {order.status === 'preparing' && (
          <button type="button" disabled={pending} onClick={() => onAction('ready_for_pickup')} className="rounded-lg bg-success px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
            Ready for pickup
          </button>
        )}
        {(order.status === 'confirmed' || order.status === 'preparing') && (
          <button type="button" disabled={pending} onClick={() => onDelay(10)} className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-60">
            Running late: +10 min
          </button>
        )}
        {order.status === 'ready_for_pickup' && <p className="text-sm text-muted">Waiting for a delivery partner.</p>}
      </div>
    </article>
  )
}
