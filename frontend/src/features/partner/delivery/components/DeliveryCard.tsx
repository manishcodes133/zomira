import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import type { Delivery } from '@/types/delivery'
import { formatRupees } from '@/utils/money'

interface Props {
  delivery: Delivery
  pending: boolean
  error: unknown
  onStep: (action: 'pickup' | 'start' | 'release', reason?: string) => void
  onComplete: (cashCollected: boolean) => void
}

const LABELS: Record<Delivery['status'], string> = {
  searching: 'Searching',
  offered: 'Offered',
  assigned: 'Assigned — collect from restaurant',
  picked_up: 'Picked up',
  out_for_delivery: 'On the way',
  delivered: 'Delivered',
  assignment_failed: 'No partner found',
}

/** One delivery the partner holds, with only the next valid step offered. Customer details appear only while held. */
export function DeliveryCard({ delivery, pending, error, onStep, onComplete }: Props) {
  const [cashConfirmed, setCashConfirmed] = useState(false)
  const [giveBack, setGiveBack] = useState(false)
  const [reason, setReason] = useState('')
  const isCod = delivery.payment_method === 'cod'
  const address = delivery.customer ?? delivery.restaurant_address

  return (
    <article aria-label={`Delivery ${delivery.order_number}`} className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-bold">{delivery.order_number}</p>
          <p className="text-xs text-muted">{LABELS[delivery.status]}</p>
        </div>
        {isCod && delivery.cod_amount && delivery.status !== 'delivered' && (
          <span className="rounded-full bg-warning/15 px-2.5 py-1 text-xs font-semibold text-warning">
            Collect {formatRupees(delivery.cod_amount)}
          </span>
        )}
      </header>

      <div className="grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Pick up from</p>
          <p className="font-semibold">{delivery.restaurant_name}</p>
          <p className="text-muted">
            {delivery.restaurant_address.line1}, {delivery.restaurant_address.city} {delivery.restaurant_address.postal_code}
          </p>
        </div>
        {address && delivery.customer && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">Deliver to</p>
            <p className="font-semibold">{delivery.customer.name}</p>
            <p className="text-muted">
              {delivery.customer.line1}
              {delivery.customer.line2 ? `, ${delivery.customer.line2}` : ''}
              {delivery.customer.landmark ? ` (near ${delivery.customer.landmark})` : ''}, {delivery.customer.city}{' '}
              {delivery.customer.postal_code}
            </p>
            {delivery.customer_phone && <p className="text-muted">Phone {delivery.customer_phone}</p>}
          </div>
        )}
      </div>

      {delivery.status === 'assigned' && (
        <div className="flex flex-wrap gap-2">
          <button type="button" disabled={pending} onClick={() => onStep('pickup')} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
            Picked up
          </button>
          {!giveBack ? (
            <button type="button" onClick={() => setGiveBack(true)} className="rounded-lg px-4 py-2 text-sm font-semibold text-error hover:bg-error/10">
              Give back
            </button>
          ) : (
            <div className="flex w-full flex-wrap gap-2">
              <input
                aria-label="Reason for giving back"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Why? (optional)"
                className="flex-1 rounded-lg border border-secondary/20 px-3 py-2 text-sm"
                maxLength={200}
              />
              <button type="button" disabled={pending} onClick={() => onStep('release', reason || undefined)} className="rounded-lg bg-error px-4 py-2 text-sm font-semibold text-white">
                Confirm give back
              </button>
            </div>
          )}
        </div>
      )}

      {delivery.status === 'picked_up' && (
        <button type="button" disabled={pending} onClick={() => onStep('start')} className="self-start rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
          Start delivery
        </button>
      )}

      {delivery.status === 'out_for_delivery' && (
        <div className="flex flex-col gap-2">
          {isCod && (
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={cashConfirmed} onChange={(event) => setCashConfirmed(event.target.checked)} />
              I collected {formatRupees(delivery.cod_amount ?? '0')} in cash
            </label>
          )}
          <button
            type="button"
            disabled={pending || (isCod && !cashConfirmed)}
            onClick={() => onComplete(cashConfirmed)}
            className="self-start rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            Mark delivered
          </button>
        </div>
      )}

      {error ? (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(error)}
        </p>
      ) : null}
    </article>
  )
}
