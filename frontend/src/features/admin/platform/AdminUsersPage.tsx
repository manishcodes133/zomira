import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import { AdminHeader } from './AdminTabs'
import { MIN_REASON_LENGTH, formatDateTime, humanize } from './format'
import { useAdminUsers, useSetUserActive } from './usePlatformAdmin'
import type { AdminUser } from '@/types/platform'

const ROLES = ['', 'customer', 'restaurant_owner', 'delivery_partner', 'super_admin'] as const

export default function AdminUsersPage() {
  const [search, setSearch] = useState('')
  const [role, setRole] = useState<string>('')
  const query = useAdminUsers(search.trim(), role)

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-12 sm:px-6">
      <AdminHeader title="Users" description="Find accounts by email or name. Suspending an account ends its sessions at once." />

      <div className="flex flex-wrap gap-3">
        <label className="flex flex-1 flex-col gap-1 text-sm font-semibold">
          Search
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Email or name"
            className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Role
          <select
            value={role}
            onChange={(event) => setRole(event.target.value)}
            className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
          >
            {ROLES.map((value) => (
              <option key={value || 'all'} value={value}>
                {value ? humanize(value) : 'All roles'}
              </option>
            ))}
          </select>
        </label>
      </div>

      {query.isPending && <p className="text-muted">Loading users…</p>}
      {query.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(query.error)}
        </p>
      )}
      {query.data && query.data.items.length === 0 && <p className="text-muted">No users match.</p>}

      <ul className="flex flex-col gap-3">
        {query.data?.items.map((user) => (
          <li key={user.id}>
            <UserRow user={user} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function UserRow({ user }: { user: AdminUser }) {
  const [reason, setReason] = useState('')
  const [showSuspend, setShowSuspend] = useState(false)
  const mutation = useSetUserActive()
  const isAdmin = user.roles.includes('super_admin')

  return (
    <article className="flex flex-col gap-3 rounded-card bg-surface p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="font-bold">{user.full_name}</h2>
          <p className="text-sm text-muted">
            {user.email}
            {user.phone ? ` · ${user.phone}` : ''}
          </p>
          <p className="text-xs text-muted">
            {user.roles.map(humanize).join(', ') || 'No roles'} · joined {formatDateTime(user.created_at)}
          </p>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-xs font-semibold ${
            user.is_active ? 'bg-success/10 text-success' : 'bg-error/10 text-error'
          }`}
        >
          {user.is_active ? 'Active' : 'Suspended'}
        </span>
      </div>

      {mutation.isError && (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(mutation.error)}
        </p>
      )}

      {user.is_active && !isAdmin && !showSuspend && (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowSuspend(true)}
            className="rounded-lg border border-error px-4 py-2 text-sm font-semibold text-error hover:bg-error/5"
          >
            Suspend
          </button>
        </div>
      )}

      {showSuspend && (
        <div className="flex flex-col gap-3 border-t border-secondary/10 pt-3">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Reason (recorded in the audit log)
            <textarea
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              rows={2}
              maxLength={500}
              className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
            />
          </label>
          <div className="flex justify-end gap-3">
            <button type="button" onClick={() => setShowSuspend(false)} className="rounded-lg px-4 py-2 text-sm font-semibold hover:bg-background">
              Cancel
            </button>
            <button
              type="button"
              disabled={mutation.isPending || reason.trim().length < MIN_REASON_LENGTH}
              onClick={() => mutation.mutate({ userId: user.id, active: false, reason: reason.trim() })}
              className="rounded-lg bg-error px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              Confirm suspension
            </button>
          </div>
        </div>
      )}

      {!user.is_active && (
        <div className="flex justify-end">
          <button
            type="button"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate({ userId: user.id, active: true })}
            className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
          >
            Reactivate
          </button>
        </div>
      )}
    </article>
  )
}
