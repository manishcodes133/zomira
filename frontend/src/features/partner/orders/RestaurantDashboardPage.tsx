import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { getErrorMessage } from '@/services/apiClient'
import { useRestaurantSummary } from '@/features/partner/orders/useRestaurantOrders'
import { formatRupees } from '@/utils/money'

const WINDOWS = [1, 7, 30] as const

/** Restaurant analytics at /partner/restaurants/:id/dashboard. Every figure comes from the server. */
export default function RestaurantDashboardPage() {
  const { id = '' } = useParams()
  const [days, setDays] = useState<number>(7)
  const summary = useRestaurantSummary(id, days)

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-10 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Dashboard</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">How the restaurant is doing</h1>
        </div>
        <div role="group" aria-label="Time window" className="flex rounded-lg border border-secondary/20 p-1 text-sm font-semibold">
          {WINDOWS.map((window) => (
            <button
              key={window}
              type="button"
              aria-pressed={days === window}
              onClick={() => setDays(window)}
              className={`rounded-md px-3 py-1.5 ${days === window ? 'bg-primary text-white' : 'hover:bg-background'}`}
            >
              {window === 1 ? 'Today' : `${window} days`}
            </button>
          ))}
        </div>
      </header>

      <div className="flex flex-wrap gap-3 text-sm">
        <Link to={`/partner/restaurants/${id}/orders`} className="font-semibold text-primary-dark hover:underline">
          ← Live orders
        </Link>
      </div>

      {summary.isPending && <div className="h-40 animate-pulse rounded-card bg-secondary/5" aria-busy="true" aria-label="Loading dashboard" />}
      {summary.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(summary.error)}
        </p>
      )}

      {summary.data && (
        <>
          <dl className="grid gap-4 sm:grid-cols-4">
            <Stat label="Orders" value={String(summary.data.orders)} />
            <Stat label="Revenue" value={formatRupees(summary.data.revenue)} hint="Excludes cancelled, rejected and unpaid" />
            <Stat label="Open now" value={String(summary.data.open_orders)} />
            <Stat
              label="Avg. time to accept"
              value={summary.data.average_acceptance_minutes ? `${summary.data.average_acceptance_minutes} min` : '—'}
            />
          </dl>

          <div className="grid gap-6 md:grid-cols-2">
            <section aria-labelledby="status-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
              <h2 id="status-heading" className="text-lg font-bold">
                By status
              </h2>
              {Object.keys(summary.data.by_status).length === 0 ? (
                <p className="text-sm text-muted">No orders in this period.</p>
              ) : (
                <ul className="flex flex-col gap-1.5 text-sm">
                  {Object.entries(summary.data.by_status).map(([status, count]) => (
                    <li key={status} className="flex justify-between">
                      <span className="capitalize">{status.replace(/_/g, ' ')}</span>
                      <span className="font-semibold">{count}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-labelledby="top-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
              <h2 id="top-heading" className="text-lg font-bold">
                Top dishes
              </h2>
              {summary.data.top_items.length === 0 ? (
                <p className="text-sm text-muted">No sales in this period.</p>
              ) : (
                <ol className="flex flex-col gap-1.5 text-sm">
                  {summary.data.top_items.map((item) => (
                    <li key={item.name} className="flex justify-between gap-3">
                      <span>
                        {item.quantity} × {item.name}
                      </span>
                      <span className="font-semibold">{formatRupees(item.revenue)}</span>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          </div>

          <section aria-labelledby="daily-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
            <h2 id="daily-heading" className="text-lg font-bold">
              Revenue by day
            </h2>
            <DailyBars points={summary.data.daily} />
          </section>
        </>
      )}
    </section>
  )
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-card border border-secondary/10 bg-surface p-5">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="text-2xl font-extrabold">{value}</dd>
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  )
}

function DailyBars({ points }: { points: { date: string; orders: number; revenue: string }[] }) {
  const max = Math.max(1, ...points.map((point) => Number(point.revenue)))
  return (
    <ul className="flex flex-col gap-2 text-sm">
      {points.map((point) => (
        <li key={point.date} className="grid grid-cols-[6rem_1fr_auto] items-center gap-3">
          <span className="text-muted">
            {new Date(`${point.date}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}
          </span>
          <span className="h-3 overflow-hidden rounded-full bg-secondary/10">
            <span className="block h-full rounded-full bg-primary" style={{ width: `${(Number(point.revenue) / max) * 100}%` }} />
          </span>
          <span className="whitespace-nowrap text-right">
            {point.orders} {point.orders === 1 ? 'order' : 'orders'} · {formatRupees(point.revenue)}
          </span>
        </li>
      ))}
    </ul>
  )
}
