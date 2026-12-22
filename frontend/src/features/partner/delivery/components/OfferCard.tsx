import { getErrorMessage } from '@/services/apiClient'
import type { DeliveryOffer } from '@/types/delivery'
import { formatRupees } from '@/utils/money'

interface Props {
  offer: DeliveryOffer
  pending: boolean
  error: unknown
  onAccept: () => void
  onDecline: () => void
}

/** An offer shows the pickup area only. The customer's address appears after the partner accepts. */
export function OfferCard({ offer, pending, error, onAccept, onDecline }: Props) {
  const expiresAt = new Date(offer.expires_at).toLocaleTimeString('en-IN', { timeStyle: 'short' })
  return (
    <article aria-label={`Offer from ${offer.restaurant_name}`} className="flex flex-col gap-3 rounded-card border border-primary/30 bg-surface p-5">
      <div>
        <p className="font-bold">{offer.restaurant_name}</p>
        <p className="text-sm text-muted">
          {offer.restaurant_city}
          {offer.distance_km ? ` · ${Number(offer.distance_km).toFixed(1)} km away (straight line)` : ''}
        </p>
        {offer.cod_amount && <p className="text-sm font-semibold text-secondary">Cash on delivery {formatRupees(offer.cod_amount)}</p>}
        <p className="text-xs text-muted">Answer by {expiresAt}</p>
      </div>
      <div className="flex gap-2">
        <button type="button" disabled={pending} onClick={onAccept} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
          Accept
        </button>
        <button type="button" disabled={pending} onClick={onDecline} className="rounded-lg px-4 py-2 text-sm font-semibold text-muted hover:bg-background disabled:opacity-60">
          Decline
        </button>
      </div>
      {error ? (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(error)}
        </p>
      ) : null}
    </article>
  )
}
