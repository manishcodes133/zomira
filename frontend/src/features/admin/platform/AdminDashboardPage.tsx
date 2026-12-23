import { useState } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import { AdminHeader } from './AdminTabs'
import { formatRupees } from './format'
import { useDashboard } from './usePlatformAdmin'

const WINDOWS = [7, 30, 90] as const

export default function AdminDashboardPage() {
  const [days, setDays] = useState<number>(7)
  const query = useDashboard(days)
  const data = query.data

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-8 px-4 py-12 sm:px-6">
      <AdminHeader title="Platform dashboard" description="Orders, revenue and commission for the selected window." />

      <div role="group" aria-label="Time window" className="flex gap-2">
        {WINDOWS.map((window) => (
          <button
            key={window}
            type="button"
            aria-pressed={days === window}
            onClick={() => setDays(window)}
            className={`rounded-full border px-4 py-1.5 text-sm font-semibold ${
              days === window ? 'border-primary bg-primary/10 text-primary-dark' : 'border-secondary/20 hover:bg-background'
            }`}
          >
            Last {window} days
          </button>
        ))}
      </div>

      {query.isPending && <p className="text-muted">Loading figures…</p>}
      {query.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(query.error)}
        </p>
      )}

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Revenue" value={formatRupees(data.revenue)} />
            <Stat label="Platform commission" value={formatRupees(data.commission)} />
            <Stat label="Orders" value={String(data.orders)} />
            <Stat label="Customers" value={String(data.customers)} />
            <Stat label="Open orders" value={String(data.open_orders)} />
            <Stat label="Open deliveries" value={String(data.open_deliveries)} />
            <Stat label="Failed payments" value={String(data.failed_payments)} />
            <Stat label="Pending refunds" value={String(data.pending_refunds)} />
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Approved restaurants" value={String(data.approved_restaurants)} />
            <Stat label="Restaurants awaiting review" value={String(data.pending_restaurant_reviews)} />
            <Stat label="Approved delivery partners" value={String(data.approved_delivery_partners)} />
            <Stat label="Delivery applications" value={String(data.pending_delivery_applications)} />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="overflow-x-auto rounded-card bg-surface p-6 shadow-sm">
              <h2 className="mb-4 text-lg font-bold">Daily</h2>
              <table className="w-full text-left text-sm">
                <thead className="text-muted">
                  <tr>
                    <th className="py-2 font-semibold">Date</th>
                    <th className="py-2 font-semibold">Orders</th>
                    <th className="py-2 font-semibold">Revenue</th>
                    <th className="py-2 font-semibold">Commission</th>
                  </tr>
                </thead>
                <tbody>
                  {[...data.daily].reverse().map((day) => (
                    <tr key={day.date} className="border-t border-secondary/10">
                      <td className="py-2">{day.date}</td>
                      <td className="py-2">{day.orders}</td>
                      <td className="py-2">{formatRupees(day.revenue)}</td>
                      <td className="py-2">{formatRupees(day.commission)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="overflow-x-auto rounded-card bg-surface p-6 shadow-sm">
              <h2 className="mb-4 text-lg font-bold">Top restaurants</h2>
              {data.top_restaurants.length === 0 ? (
                <p className="text-muted">No settled orders in this window.</p>
              ) : (
                <table className="w-full text-left text-sm">
                  <thead className="text-muted">
                    <tr>
                      <th className="py-2 font-semibold">Restaurant</th>
                      <th className="py-2 font-semibold">Orders</th>
                      <th className="py-2 font-semibold">Revenue</th>
                      <th className="py-2 font-semibold">Commission</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.top_restaurants.map((row) => (
                      <tr key={row.restaurant_id} className="border-t border-secondary/10">
                        <td className="py-2">{row.name}</td>
                        <td className="py-2">{row.orders}</td>
                        <td className="py-2">{formatRupees(row.revenue)}</td>
                        <td className="py-2">{formatRupees(row.commission)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-card bg-surface p-5 shadow-sm">
      <span className="text-sm text-muted">{label}</span>
      <span className="text-2xl font-extrabold">{value}</span>
    </div>
  )
}
