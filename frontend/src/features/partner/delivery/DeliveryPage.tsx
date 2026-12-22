import { useState, type FormEvent } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import type { Delivery, PartnerApplicationInput, VehicleType } from '@/types/delivery'
import { DeliveryCard } from '@/features/partner/delivery/components/DeliveryCard'
import { OfferCard } from '@/features/partner/delivery/components/OfferCard'
import { useDeliveries, useDeliveryActions, useDeliveryStats, useOffers, usePartner } from '@/features/partner/delivery/useDelivery'
import { formatRupees } from '@/utils/money'

const ACTIVE: Delivery['status'][] = ['assigned', 'picked_up', 'out_for_delivery']
const VEHICLES: { value: VehicleType; label: string }[] = [
  { value: 'bicycle', label: 'Bicycle' },
  { value: 'scooter', label: 'Scooter' },
  { value: 'motorcycle', label: 'Motorcycle' },
  { value: 'car', label: 'Car' },
]

/** Delivery partner workspace at /partner/delivery. Applies, waits for approval, then works offers and deliveries. */
export default function DeliveryPage() {
  const partner = usePartner()
  const approved = partner.data?.status === 'approved'
  const offers = useOffers(approved)
  const deliveries = useDeliveries(approved)
  const stats = useDeliveryStats(approved)
  const actions = useDeliveryActions()

  if (partner.isPending) return <div className="mx-auto h-40 max-w-5xl animate-pulse px-4 py-10" aria-busy="true" />
  if (partner.isError) {
    return (
      <p role="alert" className="mx-auto max-w-5xl px-4 py-10 text-error">
        {getErrorMessage(partner.error)}
      </p>
    )
  }

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-10 sm:px-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Delivery</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight">Deliveries</h1>
      </header>

      {partner.data === null && <ApplyForm pending={actions.apply.isPending} error={actions.apply.error} onSubmit={(input) => actions.apply.mutate(input)} />}

      {partner.data && partner.data.status !== 'approved' && (
        <div role="status" className="rounded-card border border-secondary/10 bg-surface p-5">
          {partner.data.status === 'pending_review' && <p className="font-semibold">Your application is under review.</p>}
          {partner.data.status === 'rejected' && <p className="font-semibold text-error">Your application was not approved.</p>}
          {partner.data.status === 'suspended' && <p className="font-semibold text-error">Your delivery account is suspended.</p>}
          {partner.data.review_note && <p className="mt-1 text-sm text-muted">{partner.data.review_note}</p>}
        </div>
      )}

      {approved && partner.data && (
        <>
          <div className="flex flex-wrap items-center gap-4 rounded-card border border-secondary/10 bg-surface p-5">
            <button
              type="button"
              aria-pressed={partner.data.availability === 'online'}
              disabled={actions.availability.isPending}
              onClick={() => actions.availability.mutate(partner.data?.availability !== 'online')}
              className={`rounded-lg px-4 py-2 text-sm font-semibold ${partner.data.availability === 'online' ? 'bg-success text-white' : 'bg-secondary/10 text-secondary'}`}
            >
              {partner.data.availability === 'online' ? 'You are online' : 'You are offline'}
            </button>
            <ShareLocation pending={actions.location.isPending} onShare={(latitude, longitude) => actions.location.mutate({ latitude, longitude })} lastAt={partner.data.last_location_at} />
            {actions.availability.error ? <p role="alert" className="text-sm text-error">{getErrorMessage(actions.availability.error)}</p> : null}
            {actions.location.error ? <p role="alert" className="text-sm text-error">{getErrorMessage(actions.location.error)}</p> : null}
          </div>

          {stats.data && (
            <dl className="grid gap-4 sm:grid-cols-4">
              <Stat label="Delivered today" value={String(stats.data.delivered_today)} />
              <Stat label="Delivered in total" value={String(stats.data.delivered_total)} />
              <Stat label="Cash collected" value={formatRupees(stats.data.cod_collected_total)} />
              <Stat label="Open now" value={String(stats.data.open_deliveries)} />
            </dl>
          )}

          <div className="flex flex-col gap-3">
            <h2 className="text-xl font-bold">Offers</h2>
            {offers.data?.length === 0 && <p className="text-sm text-muted">No offers right now. Stay online and they will appear here.</p>}
            {offers.data?.map((offer) => (
              <OfferCard
                key={offer.id}
                offer={offer}
                pending={actions.accept.isPending || actions.decline.isPending}
                error={actions.accept.variables === offer.id ? actions.accept.error : actions.decline.variables === offer.id ? actions.decline.error : null}
                onAccept={() => actions.accept.mutate(offer.id)}
                onDecline={() => actions.decline.mutate(offer.id)}
              />
            ))}
          </div>

          <div className="flex flex-col gap-3">
            <h2 className="text-xl font-bold">Your deliveries</h2>
            {deliveries.data?.filter((d) => ACTIVE.includes(d.status)).length === 0 && (
              <p className="text-sm text-muted">Nothing in progress.</p>
            )}
            {deliveries.data
              ?.filter((d) => ACTIVE.includes(d.status))
              .map((delivery) => (
                <DeliveryCard
                  key={delivery.id}
                  delivery={delivery}
                  pending={actions.step.isPending || actions.complete.isPending}
                  error={actions.step.variables?.deliveryId === delivery.id ? actions.step.error : actions.complete.variables?.deliveryId === delivery.id ? actions.complete.error : null}
                  onStep={(action, reason) => actions.step.mutate({ deliveryId: delivery.id, action, reason })}
                  onComplete={(cashCollected) => actions.complete.mutate({ deliveryId: delivery.id, cashCollected })}
                />
              ))}
          </div>

          <div className="flex flex-col gap-3">
            <h2 className="text-xl font-bold">History</h2>
            {deliveries.data?.filter((d) => !ACTIVE.includes(d.status)).length === 0 && <p className="text-sm text-muted">No finished deliveries yet.</p>}
            <ul className="divide-y divide-secondary/10 rounded-card border border-secondary/10 bg-surface">
              {deliveries.data
                ?.filter((d) => !ACTIVE.includes(d.status))
                .map((delivery) => (
                  <li key={delivery.id} className="flex flex-wrap justify-between gap-2 px-5 py-3 text-sm">
                    <span className="font-semibold">{delivery.order_number}</span>
                    <span className="text-muted">{delivery.restaurant_name}</span>
                    <span className="text-muted">{delivery.status === 'delivered' ? 'Delivered' : delivery.status}</span>
                    {delivery.cod_collected_at && delivery.cod_amount && <span>{formatRupees(delivery.cod_amount)} cash</span>}
                  </li>
                ))}
            </ul>
          </div>
        </>
      )}
    </section>
  )
}

function ShareLocation({ pending, lastAt, onShare }: { pending: boolean; lastAt: string | null; onShare: (lat: number, lon: number) => void }) {
  const [message, setMessage] = useState<string | null>(null)
  const share = () => {
    if (!navigator.geolocation) {
      setMessage('This browser cannot share a location.')
      return
    }
    setMessage(null)
    navigator.geolocation.getCurrentPosition(
      (position) => onShare(position.coords.latitude, position.coords.longitude),
      () => setMessage('Location permission was not granted.'),
      { enableHighAccuracy: true, timeout: 10_000 },
    )
  }
  return (
    <div className="flex items-center gap-3 text-sm">
      <button type="button" disabled={pending} onClick={share} className="rounded-lg border border-secondary/20 px-4 py-2 font-semibold hover:bg-background disabled:opacity-60">
        Share my location
      </button>
      {lastAt && <span className="text-muted">Last shared {new Date(lastAt).toLocaleTimeString('en-IN', { timeStyle: 'short' })}</span>}
      {message && <span className="text-error">{message}</span>}
    </div>
  )
}

function ApplyForm({ pending, error, onSubmit }: { pending: boolean; error: unknown; onSubmit: (input: PartnerApplicationInput) => void }) {
  const [vehicle, setVehicle] = useState<VehicleType>('bicycle')
  const [number, setNumber] = useState('')
  const [city, setCity] = useState('')
  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSubmit({ vehicle_type: vehicle, vehicle_number: number || undefined, city })
  }
  return (
    <form onSubmit={submit} className="flex max-w-lg flex-col gap-4 rounded-card border border-secondary/10 bg-surface p-6">
      <div>
        <h2 className="text-xl font-bold">Apply to deliver</h2>
        <p className="text-sm text-muted">An administrator reviews every application before you can accept deliveries.</p>
      </div>
      <label className="flex flex-col gap-1 text-sm font-semibold">
        Vehicle
        <select value={vehicle} onChange={(event) => setVehicle(event.target.value as VehicleType)} className="rounded-lg border border-secondary/20 px-3 py-2 font-normal">
          {VEHICLES.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1 text-sm font-semibold">
        Registration number (optional)
        <input value={number} onChange={(event) => setNumber(event.target.value)} maxLength={20} className="rounded-lg border border-secondary/20 px-3 py-2 font-normal" />
      </label>
      <label className="flex flex-col gap-1 text-sm font-semibold">
        City
        <input required value={city} onChange={(event) => setCity(event.target.value)} minLength={2} maxLength={80} className="rounded-lg border border-secondary/20 px-3 py-2 font-normal" />
      </label>
      {error ? (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(error)}
        </p>
      ) : null}
      <button type="submit" disabled={pending} className="self-start rounded-lg bg-primary px-5 py-2.5 font-semibold text-white disabled:opacity-60">
        Submit application
      </button>
    </form>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-card border border-secondary/10 bg-surface p-5">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="mt-1 text-2xl font-extrabold">{value}</dd>
    </div>
  )
}
