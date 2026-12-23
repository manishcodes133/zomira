import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import { AdminHeader } from './AdminTabs'
import { useCommissions, useDefaultCommission, useSetDefaultCommission, useSetRestaurantCommission } from './usePlatformAdmin'
import type { CommissionRow } from '@/types/platform'

export default function AdminCommissionsPage() {
  const defaultQuery = useDefaultCommission()
  const setDefault = useSetDefaultCommission()
  const [draft, setDraft] = useState<string | null>(null)
  const rows = useCommissions()

  const shownDefault = draft ?? defaultQuery.data ?? ''

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-12 sm:px-6">
      <AdminHeader
        title="Commissions"
        description="The platform keeps this share of each order's food value. A restaurant override replaces the default for that restaurant."
      />

      <div className="flex flex-col gap-4 rounded-card bg-surface p-6 shadow-sm">
        <h2 className="text-lg font-bold">Default commission</h2>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Percent of food value
            <input
              value={shownDefault}
              onChange={(event) => setDraft(event.target.value)}
              inputMode="decimal"
              className="w-40 rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
            />
          </label>
          <button
            type="button"
            disabled={setDefault.isPending || draft === null}
            onClick={() => draft !== null && setDefault.mutate(draft.trim(), { onSuccess: () => setDraft(null) })}
            className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
          >
            Save default
          </button>
        </div>
        {defaultQuery.isError && (
          <p role="alert" className="text-sm text-error">
            {getErrorMessage(defaultQuery.error)}
          </p>
        )}
        {setDefault.isError && (
          <p role="alert" className="text-sm text-error">
            {getErrorMessage(setDefault.error)}
          </p>
        )}
      </div>

      {rows.isPending && <p className="text-muted">Loading restaurants…</p>}
      {rows.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(rows.error)}
        </p>
      )}

      <ul className="flex flex-col gap-3">
        {rows.data?.items.map((row) => (
          <li key={row.restaurant_id}>
            <RestaurantCommissionRow row={row} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function RestaurantCommissionRow({ row }: { row: CommissionRow }) {
  const [draft, setDraft] = useState<string | null>(null)
  const mutation = useSetRestaurantCommission()

  return (
    <article className="flex flex-wrap items-end justify-between gap-4 rounded-card bg-surface p-5 shadow-sm">
      <div className="flex flex-col gap-1">
        <h2 className="font-bold">{row.name}</h2>
        <p className="text-sm text-muted">
          Effective commission {row.effective_percent}%{row.percent === null ? ' (platform default)' : ' (override)'}
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Override %
          <input
            value={draft ?? row.percent ?? ''}
            placeholder="Default"
            onChange={(event) => setDraft(event.target.value)}
            inputMode="decimal"
            className="w-32 rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
          />
        </label>
        <button
          type="button"
          disabled={mutation.isPending || draft === null || draft.trim() === ''}
          onClick={() => draft !== null && mutation.mutate({ restaurantId: row.restaurant_id, percent: draft.trim() }, { onSuccess: () => setDraft(null) })}
          className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
        >
          Save
        </button>
        <button
          type="button"
          disabled={mutation.isPending || row.percent === null}
          onClick={() => mutation.mutate({ restaurantId: row.restaurant_id, percent: null }, { onSuccess: () => setDraft(null) })}
          className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-60"
        >
          Use default
        </button>
      </div>
      {mutation.isError && (
        <p role="alert" className="w-full text-sm text-error">
          {getErrorMessage(mutation.error)}
        </p>
      )}
    </article>
  )
}
