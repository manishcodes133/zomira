import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { StatusBadge } from '@/features/restaurants/components/StatusBadge'
import { restaurantKeys } from '@/features/restaurants/useRestaurants'
import { getErrorMessage } from '@/services/apiClient'
import * as api from '@/services/restaurantService'
import type { ReviewStatusFilter } from '@/services/restaurantService'
import type { Restaurant } from '@/types/restaurant'

const TABS: { value: ReviewStatusFilter; label: string }[] = [
  { value: 'pending_approval', label: 'Awaiting review' },
  { value: 'rejected', label: 'Changes requested' },
  { value: 'approved', label: 'Approved' },
  { value: 'suspended', label: 'Suspended' },
]

const MIN_REASON_LENGTH = 5

export default function ReviewQueuePage() {
  const [status, setStatus] = useState<ReviewStatusFilter>('pending_approval')
  const query = useQuery({
    queryKey: restaurantKeys.review(status),
    queryFn: () => api.listForReview(status),
  })

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-12 sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-extrabold tracking-tight">Restaurant reviews</h1>
        <p className="text-muted">Approve restaurants, request changes, or suspend and reactivate live listings.</p>
      </header>

      <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-2">
        {TABS.map((tab) => (
          <button
            key={tab.value}
            type="button"
            aria-pressed={status === tab.value}
            onClick={() => setStatus(tab.value)}
            className={`rounded-full border px-4 py-1.5 text-sm font-semibold transition ${
              status === tab.value
                ? 'border-primary bg-primary/10 text-primary-dark'
                : 'border-secondary/20 hover:bg-background'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {query.isPending && <p className="text-muted">Loading restaurants…</p>}
      {query.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(query.error)}
        </p>
      )}
      {query.data && query.data.items.length === 0 && <p className="text-muted">No restaurants in this list.</p>}

      <ul className="flex flex-col gap-4">
        {query.data?.items.map((restaurant) => (
          <li key={restaurant.id}>
            <ReviewCard restaurant={restaurant} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function ReviewCard({ restaurant }: { restaurant: Restaurant }) {
  const queryClient = useQueryClient()
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string | null>(null)

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['admin', 'restaurants'] })
    void queryClient.invalidateQueries({ queryKey: ['restaurants'] })
  }

  const approve = useMutation({ mutationFn: () => api.approveRestaurant(restaurant.id), onSuccess: refresh })
  const reject = useMutation({
    mutationFn: () => api.rejectRestaurant(restaurant.id, reason.trim()),
    onSuccess: refresh,
  })
  const suspend = useMutation({
    mutationFn: () => api.suspendRestaurant(restaurant.id, reason.trim()),
    onSuccess: refresh,
  })
  const reactivate = useMutation({ mutationFn: () => api.reactivateRestaurant(restaurant.id), onSuccess: refresh })

  const mutations = [approve, reject, suspend, reactivate]
  const busy = mutations.some((mutation) => mutation.isPending)
  const failed = mutations.find((mutation) => mutation.isError)

  // The API requires a reason of 5 to 500 characters for rejections and suspensions.
  const runWithReason = (action: () => void) => {
    if (reason.trim().length < MIN_REASON_LENGTH) {
      setReasonError(`Enter a reason of at least ${MIN_REASON_LENGTH} characters. The owner will see it.`)
      return
    }
    setReasonError(null)
    action()
  }

  return (
    <article className="flex flex-col gap-5 rounded-card bg-surface p-6 shadow-sm">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-xl font-bold">{restaurant.name}</h2>
          <p className="text-sm text-muted">
            {restaurant.address_line1}, {restaurant.city}, {restaurant.state} {restaurant.postal_code}
          </p>
        </div>
        <StatusBadge status={restaurant.status} />
      </header>

      <dl className="grid gap-3 text-sm sm:grid-cols-3">
        <Detail label="Phone" value={restaurant.phone} />
        <Detail label="Email" value={restaurant.email} />
        <Detail label="Submitted" value={restaurant.submitted_at ? new Date(restaurant.submitted_at).toLocaleString() : null} />
        <Detail label="FSSAI licence" value={restaurant.fssai_license_number} />
        <Detail label="GSTIN" value={restaurant.gst_number} />
        <Detail label="Minimum order" value={`₹${restaurant.min_order_amount}`} />
      </dl>

      {restaurant.description && <p className="text-sm text-secondary/80">{restaurant.description}</p>}

      {restaurant.rejection_reason && (
        <p className="rounded-lg bg-background px-4 py-2 text-sm">
          <span className="font-semibold">Last reason:</span> {restaurant.rejection_reason}
        </p>
      )}

      {restaurant.status === 'pending_approval' && (
        <div className="flex flex-col gap-4 border-t border-secondary/10 pt-5">
          <ReasonField value={reason} onChange={setReason} error={reasonError} label="Reason if changes are needed" />
          <div className="flex flex-wrap justify-end gap-3">
            <button
              type="button"
              disabled={busy}
              onClick={() => runWithReason(() => reject.mutate())}
              className="rounded-lg border border-error px-4 py-2 text-sm font-semibold text-error hover:bg-error/5 disabled:opacity-60"
            >
              Request changes
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => approve.mutate()}
              className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
            >
              Approve
            </button>
          </div>
        </div>
      )}

      {restaurant.status === 'approved' && (
        <div className="flex flex-col gap-4 border-t border-secondary/10 pt-5">
          <ReasonField value={reason} onChange={setReason} error={reasonError} label="Reason for suspension" />
          <div className="flex justify-end">
            <button
              type="button"
              disabled={busy}
              onClick={() => runWithReason(() => suspend.mutate())}
              className="rounded-lg border border-error px-4 py-2 text-sm font-semibold text-error hover:bg-error/5 disabled:opacity-60"
            >
              Suspend
            </button>
          </div>
        </div>
      )}

      {restaurant.status === 'suspended' && (
        <div className="flex justify-end border-t border-secondary/10 pt-5">
          <button
            type="button"
            disabled={busy}
            onClick={() => reactivate.mutate()}
            className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
          >
            Reactivate
          </button>
        </div>
      )}

      {failed && (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(failed.error)}
        </p>
      )}
    </article>
  )
}

function Detail({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <dt className="font-semibold">{label}</dt>
      <dd className="text-muted">{value || 'Not provided'}</dd>
    </div>
  )
}

function ReasonField({
  value,
  onChange,
  error,
  label,
}: {
  value: string
  onChange: (value: string) => void
  error: string | null
  label: string
}) {
  const id = `reason-${label.replace(/\W+/g, '-').toLowerCase()}`
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <textarea
        id={id}
        rows={2}
        maxLength={500}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={error ? true : undefined}
        className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5 outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
      />
      {error && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}
    </div>
  )
}
