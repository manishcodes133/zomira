import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import { AdminHeader } from './AdminTabs'
import { formatDateTime, formatRupees, humanize } from './format'
import { useMonitorOrders, useMonitorPayments, useMonitorRefunds } from './usePlatformAdmin'

const ORDER_STATUSES = [
  '', 'placed', 'confirmed', 'preparing', 'ready_for_pickup', 'out_for_delivery', 'delivered',
  'payment_failed', 'cancelled', 'rejected', 'refund_pending', 'refunded',
] as const

type Tab = 'orders' | 'payments' | 'refunds'

export default function AdminMonitorPage() {
  const [tab, setTab] = useState<Tab>('orders')
  const [status, setStatus] = useState<string>('')
  const orders = useMonitorOrders(status)
  const payments = useMonitorPayments()
  const refunds = useMonitorRefunds()

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-12 sm:px-6">
      <AdminHeader title="Orders & payments" description="Read-only view across restaurants. Refunds are shown here but are not issued from this screen." />

      <div role="tablist" aria-label="Monitor views" className="flex gap-2">
        {(['orders', 'payments', 'refunds'] as const).map((value) => (
          <button
            key={value}
            role="tab"
            type="button"
            aria-selected={tab === value}
            onClick={() => setTab(value)}
            className={`rounded-full border px-4 py-1.5 text-sm font-semibold capitalize ${
              tab === value ? 'border-primary bg-primary/10 text-primary-dark' : 'border-secondary/20 hover:bg-background'
            }`}
          >
            {value}
          </button>
        ))}
      </div>

      {tab === 'orders' && (
        <>
          <label className="flex w-64 flex-col gap-1 text-sm font-semibold">
            Status
            <select
              value={status}
              onChange={(event) => setStatus(event.target.value)}
              className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
            >
              {ORDER_STATUSES.map((value) => (
                <option key={value || 'all'} value={value}>
                  {value ? humanize(value) : 'All statuses'}
                </option>
              ))}
            </select>
          </label>
          <Table
            loading={orders.isPending}
            error={orders.error}
            empty={orders.data?.length === 0}
            headers={['Order', 'Restaurant', 'Status', 'Payment', 'Total', 'Placed']}
            rows={(orders.data ?? []).map((o) => [
              o.order_number,
              o.restaurant_name,
              humanize(o.status),
              `${humanize(o.payment_method)} · ${humanize(o.payment_status)}`,
              formatRupees(o.total),
              formatDateTime(o.created_at),
            ])}
          />
        </>
      )}

      {tab === 'payments' && (
        <Table
          loading={payments.isPending}
          error={payments.error}
          empty={payments.data?.length === 0}
          headers={['Order', 'Provider', 'Amount', 'Status', 'Failure', 'Created']}
          rows={(payments.data ?? []).map((p) => [
            p.order_number,
            p.provider,
            formatRupees(p.amount),
            humanize(p.status),
            p.failure_reason ?? '—',
            formatDateTime(p.created_at),
          ])}
        />
      )}

      {tab === 'refunds' && (
        <Table
          loading={refunds.isPending}
          error={refunds.error}
          empty={refunds.data?.length === 0}
          headers={['Order', 'Amount', 'Status', 'Reason', 'Failure', 'Created']}
          rows={(refunds.data ?? []).map((r) => [
            r.order_number,
            formatRupees(r.amount),
            humanize(r.status),
            r.reason ?? '—',
            r.failure_reason ?? '—',
            formatDateTime(r.created_at),
          ])}
        />
      )}
    </section>
  )
}

function Table({
  loading,
  error,
  empty,
  headers,
  rows,
}: {
  loading: boolean
  error: unknown
  empty: boolean | undefined
  headers: string[]
  rows: string[][]
}) {
  if (loading) return <p className="text-muted">Loading…</p>
  if (error) {
    return (
      <p role="alert" className="text-error">
        {getErrorMessage(error)}
      </p>
    )
  }
  return (
    <div className="overflow-x-auto rounded-card bg-surface p-6 shadow-sm">
      <table className="w-full text-left text-sm">
        <thead className="text-muted">
          <tr>
            {headers.map((header) => (
              <th key={header} className="py-2 font-semibold">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((cells, index) => (
            <tr key={index} className="border-t border-secondary/10">
              {cells.map((cell, cellIndex) => (
                <td key={cellIndex} className="py-2 pr-4">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {empty && <p className="pt-4 text-muted">Nothing to show.</p>}
    </div>
  )
}
