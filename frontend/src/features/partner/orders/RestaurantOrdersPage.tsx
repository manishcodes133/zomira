import { Link, useParams } from 'react-router'
import { useRealtimeTopic } from '@/features/realtime/useRealtimeTopic'
import { getErrorMessage } from '@/services/apiClient'
import { OrderCard } from '@/features/partner/orders/components/OrderCard'
import { useOrderAction, useRestaurantQueue } from '@/features/partner/orders/useRestaurantOrders'
import type { OrderDetail, RestaurantOrderTarget } from '@/types/orders'

const COLUMNS: { title: string; statuses: string[] }[] = [
  { title: 'New', statuses: ['placed'] },
  { title: 'Preparing', statuses: ['confirmed', 'preparing'] },
  { title: 'Ready', statuses: ['ready_for_pickup'] },
]

/** The kitchen queue at /partner/restaurants/:id/orders. It refreshes every 15 seconds. */
export default function RestaurantOrdersPage() {
  const { id = '' } = useParams()
  const queue = useRestaurantQueue(id)
  // New and changed orders arrive over the socket; the queue refreshes itself when they do.
  useRealtimeTopic(id ? `restaurant:${id}` : undefined)
  const actions = useOrderAction(id)

  const act = (order: OrderDetail, to: RestaurantOrderTarget, reason?: string) =>
    actions.status.mutate({ orderId: order.id, to, reason })

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <nav aria-label="Breadcrumb" className="text-sm text-muted">
        <Link to={`/partner/restaurants/${id}`} className="font-semibold text-primary-dark hover:underline">
          Restaurant
        </Link>{' '}
        / Orders
      </nav>

      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Kitchen</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">Live orders</h1>
        </div>
        <Link
          to={`/partner/restaurants/${id}/dashboard`}
          className="rounded-lg border border-primary px-4 py-2 text-sm font-semibold text-primary-dark hover:bg-primary/5"
        >
          Dashboard
        </Link>
      </header>

      {queue.isPending && (
        <div className="h-40 animate-pulse rounded-card bg-secondary/5" aria-busy="true" aria-label="Loading orders" />
      )}
      {queue.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(queue.error)}
        </p>
      )}

      {queue.data && (
        <div className="grid gap-6 lg:grid-cols-3">
          {COLUMNS.map((column) => {
            const orders = queue.data.filter((order) => column.statuses.includes(order.status))
            return (
              <section key={column.title} aria-labelledby={`col-${column.title}`} className="flex flex-col gap-3">
                <h2 id={`col-${column.title}`} className="flex items-center justify-between text-lg font-bold">
                  {column.title}
                  <span className="rounded-full bg-secondary/10 px-2.5 py-0.5 text-sm font-semibold">{orders.length}</span>
                </h2>
                {orders.length === 0 ? (
                  <p className="rounded-card border border-dashed border-secondary/20 px-4 py-8 text-center text-sm text-muted">
                    Nothing here right now.
                  </p>
                ) : (
                  orders.map((order) => (
                    <OrderCard
                      key={order.id}
                      order={order}
                      pending={actions.status.isPending || actions.delay.isPending}
                      error={
                        actions.status.variables?.orderId === order.id && actions.status.isError
                          ? actions.status.error
                          : actions.delay.variables?.orderId === order.id && actions.delay.isError
                            ? actions.delay.error
                            : null
                      }
                      onAction={(to, reason) => act(order, to, reason)}
                      onDelay={(minutes) => actions.delay.mutate({ orderId: order.id, minutes })}
                    />
                  ))
                )}
              </section>
            )
          })}
        </div>
      )}
    </section>
  )
}
