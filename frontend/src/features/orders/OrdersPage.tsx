import { Link } from 'react-router'
import { getErrorMessage } from '@/services/apiClient'
import { OrderStatusBadge } from '@/features/orders/components/OrderStatus'
import { useOrders } from '@/features/orders/useOrders'
import { formatRupees } from '@/utils/money'

/** Order history at /orders, newest first. */
export default function OrdersPage() {
  const orders = useOrders()

  if (orders.isPending) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-10" aria-busy="true" aria-label="Loading your orders">
        <div className="h-8 w-1/3 animate-pulse rounded bg-secondary/10" />
        <div className="h-24 animate-pulse rounded-card bg-secondary/5" />
      </div>
    )
  }

  if (orders.isError) {
    return (
      <p role="alert" className="mx-auto max-w-md px-4 py-24 text-center text-error">
        {getErrorMessage(orders.error)}
      </p>
    )
  }

  return (
    <section className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-10 sm:px-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Orders</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight">Your orders</h1>
      </header>

      {orders.data.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-card border border-dashed border-secondary/20 px-6 py-16 text-center">
          <p className="text-muted">You have not placed an order yet.</p>
          <Link to="/restaurants" className="font-semibold text-primary-dark underline underline-offset-4">
            Browse restaurants
          </Link>
        </div>
      ) : (
        <ul className="flex flex-col gap-3">
          {orders.data.map((order) => (
            <li key={order.id}>
              <Link
                to={`/orders/${order.id}`}
                className="flex flex-col gap-2 rounded-card border border-secondary/10 bg-surface p-5 transition hover:border-primary/40"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold">{order.restaurant_name}</span>
                  <OrderStatusBadge status={order.status} />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
                  <span>
                    {order.order_number} · {order.item_count} {order.item_count === 1 ? 'item' : 'items'} ·{' '}
                    {new Date(order.created_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}
                  </span>
                  <span className="font-semibold text-secondary">{formatRupees(order.total)}</span>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
