import { Link } from 'react-router'
import { getErrorMessage } from '@/services/apiClient'
import { useNotificationActions, useNotifications } from '@/features/notifications/useNotifications'

/** Notifications at /notifications. Opening one marks it read. Order links go to the order page. */
export default function NotificationsPage() {
  const list = useNotifications(true)
  const { read, readAll } = useNotificationActions()

  return (
    <section className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-10 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Notifications</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">What's new</h1>
        </div>
        {list.data && list.data.unread_count > 0 && (
          <button
            type="button"
            disabled={readAll.isPending}
            onClick={() => readAll.mutate()}
            className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-60"
          >
            Mark all as read
          </button>
        )}
      </header>

      {list.isPending && <div className="h-32 animate-pulse rounded-card bg-secondary/5" aria-busy="true" aria-label="Loading notifications" />}
      {list.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(list.error)}
        </p>
      )}
      {list.data?.items.length === 0 && <p className="text-muted">Nothing yet. Updates about your orders and deliveries appear here.</p>}

      <ul className="divide-y divide-secondary/10 rounded-card border border-secondary/10 bg-surface">
        {list.data?.items.map((item) => {
          const orderId = typeof item.data.order_id === 'string' ? item.data.order_id : null
          const unread = item.read_at === null
          const content = (
            <>
              <p className={`text-sm ${unread ? 'font-bold' : 'font-semibold text-muted'}`}>
                {unread && <span aria-hidden="true" className="mr-2 inline-block h-2 w-2 rounded-full bg-primary align-middle" />}
                {item.title}
              </p>
              <p className="text-sm text-muted">{item.body}</p>
              <p className="mt-1 text-xs text-muted">{new Date(item.created_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</p>
            </>
          )
          return (
            <li key={item.id} className="px-5 py-4" onClick={() => unread && read.mutate(item.id)}>
              {orderId && item.kind.startsWith('order.') ? (
                <Link to={`/orders/${orderId}`} className="block hover:underline">
                  {content}
                </Link>
              ) : (
                content
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
