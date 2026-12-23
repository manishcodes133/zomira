import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import { AdminHeader } from './AdminTabs'
import { formatDateTime, humanize } from './format'
import { useAuditLog } from './usePlatformAdmin'

const ENTITY_TYPES = ['', 'user', 'coupon', 'settings', 'commission', 'restaurant', 'delivery_partner'] as const

export default function AdminAuditPage() {
  const [entityType, setEntityType] = useState<string>('')
  const query = useAuditLog(entityType)

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-12 sm:px-6">
      <AdminHeader title="Audit log" description="Every administrative change, newest first, with who made it and the details recorded." />

      <label className="flex w-64 flex-col gap-1 text-sm font-semibold">
        Area
        <select
          value={entityType}
          onChange={(event) => setEntityType(event.target.value)}
          className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
        >
          {ENTITY_TYPES.map((value) => (
            <option key={value || 'all'} value={value}>
              {value ? humanize(value) : 'All areas'}
            </option>
          ))}
        </select>
      </label>

      {query.isPending && <p className="text-muted">Loading audit log…</p>}
      {query.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(query.error)}
        </p>
      )}

      <div className="overflow-x-auto rounded-card bg-surface p-6 shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="text-muted">
            <tr>
              <th className="py-2 font-semibold">When</th>
              <th className="py-2 font-semibold">Who</th>
              <th className="py-2 font-semibold">Action</th>
              <th className="py-2 font-semibold">Target</th>
              <th className="py-2 font-semibold">Details</th>
            </tr>
          </thead>
          <tbody>
            {query.data?.items.map((entry) => (
              <tr key={entry.id} className="border-t border-secondary/10 align-top">
                <td className="py-2 pr-4 whitespace-nowrap">{formatDateTime(entry.created_at)}</td>
                <td className="py-2 pr-4">{entry.actor_email ?? 'System'}</td>
                <td className="py-2 pr-4 font-semibold">{entry.action}</td>
                <td className="py-2 pr-4">
                  {humanize(entry.entity_type)} <span className="text-xs text-muted">{entry.entity_id.slice(0, 8)}</span>
                </td>
                <td className="py-2 text-xs text-muted">{entry.details ? JSON.stringify(entry.details) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {query.data && query.data.items.length === 0 && <p className="pt-4 text-muted">No entries yet.</p>}
      </div>
    </section>
  )
}
