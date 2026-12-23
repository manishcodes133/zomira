import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import type { PartnerAction } from '@/services/platformService'
import { AdminHeader } from './AdminTabs'
import { MIN_REASON_LENGTH, formatDateTime, humanize } from './format'
import { useDeliveryPartners, usePartnerAction } from './usePlatformAdmin'
import type { DeliveryPartnerReview } from '@/types/platform'

const FILTERS = [
  { value: 'pending_review', label: 'Applications' },
  { value: 'approved', label: 'Approved' },
  { value: 'suspended', label: 'Suspended' },
  { value: 'rejected', label: 'Rejected' },
] as const

export default function AdminPartnersPage() {
  const [status, setStatus] = useState<string>('pending_review')
  const query = useDeliveryPartners(status)

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-12 sm:px-6">
      <AdminHeader title="Delivery partners" description="Approve applications, and suspend or reinstate riders. Reasons are shown to the rider." />

      <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-2">
        {FILTERS.map((filter) => (
          <button
            key={filter.value}
            type="button"
            aria-pressed={status === filter.value}
            onClick={() => setStatus(filter.value)}
            className={`rounded-full border px-4 py-1.5 text-sm font-semibold ${
              status === filter.value ? 'border-primary bg-primary/10 text-primary-dark' : 'border-secondary/20 hover:bg-background'
            }`}
          >
            {filter.label}
          </button>
        ))}
      </div>

      {query.isPending && <p className="text-muted">Loading partners…</p>}
      {query.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(query.error)}
        </p>
      )}
      {query.data && query.data.items.length === 0 && <p className="text-muted">Nobody in this list.</p>}

      <ul className="flex flex-col gap-4">
        {query.data?.items.map((partner) => (
          <li key={partner.id}>
            <PartnerCard partner={partner} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function PartnerCard({ partner }: { partner: DeliveryPartnerReview }) {
  const [reason, setReason] = useState('')
  const [reasonFor, setReasonFor] = useState<PartnerAction | null>(null)
  const mutation = usePartnerAction()

  const run = (action: PartnerAction) => {
    if (action === 'reject' || action === 'suspend') {
      setReasonFor(action)
      return
    }
    mutation.mutate({ partnerId: partner.id, action })
  }

  const confirmReason = () => {
    if (!reasonFor) return
    mutation.mutate({ partnerId: partner.id, action: reasonFor, reason: reason.trim() }, { onSuccess: () => setReasonFor(null) })
  }

  return (
    <article className="flex flex-col gap-4 rounded-card bg-surface p-6 shadow-sm">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-bold">{partner.full_name}</h2>
          <p className="text-sm text-muted">
            {partner.email}
            {partner.phone ? ` · ${partner.phone}` : ''}
          </p>
          <p className="text-sm text-muted">
            {partner.city} · {humanize(partner.vehicle_type)}
            {partner.vehicle_number ? ` · ${partner.vehicle_number}` : ''} · applied {formatDateTime(partner.created_at)}
          </p>
        </div>
        <span className="rounded-full bg-background px-3 py-1 text-xs font-semibold capitalize">{humanize(partner.status)}</span>
      </header>

      {partner.review_note && (
        <p className="rounded-lg bg-background px-4 py-2 text-sm">
          <span className="font-semibold">Last note:</span> {partner.review_note}
        </p>
      )}

      {mutation.isError && (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(mutation.error)}
        </p>
      )}

      {reasonFor && (
        <div className="flex flex-col gap-3 border-t border-secondary/10 pt-4">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            {reasonFor === 'reject' ? 'Reason for rejecting' : 'Reason for suspending'}
            <textarea
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              rows={2}
              maxLength={500}
              className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
            />
          </label>
          <div className="flex justify-end gap-3">
            <button type="button" onClick={() => setReasonFor(null)} className="rounded-lg px-4 py-2 text-sm font-semibold hover:bg-background">
              Cancel
            </button>
            <button
              type="button"
              disabled={mutation.isPending || reason.trim().length < MIN_REASON_LENGTH}
              onClick={confirmReason}
              className="rounded-lg bg-error px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              Confirm
            </button>
          </div>
        </div>
      )}

      {!reasonFor && (
        <div className="flex flex-wrap justify-end gap-3">
          {partner.status === 'pending_review' && (
            <>
              <button type="button" disabled={mutation.isPending} onClick={() => run('reject')} className="rounded-lg border border-error px-4 py-2 text-sm font-semibold text-error hover:bg-error/5 disabled:opacity-60">
                Reject
              </button>
              <button type="button" disabled={mutation.isPending} onClick={() => run('approve')} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60">
                Approve
              </button>
            </>
          )}
          {partner.status === 'approved' && (
            <button type="button" disabled={mutation.isPending} onClick={() => run('suspend')} className="rounded-lg border border-error px-4 py-2 text-sm font-semibold text-error hover:bg-error/5 disabled:opacity-60">
              Suspend
            </button>
          )}
          {partner.status === 'suspended' && (
            <button type="button" disabled={mutation.isPending} onClick={() => run('reinstate')} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60">
              Reinstate
            </button>
          )}
        </div>
      )}
    </article>
  )
}
