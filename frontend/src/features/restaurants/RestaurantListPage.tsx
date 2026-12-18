import { Link } from 'react-router'
import { useMyRestaurants } from '@/features/restaurants/useRestaurants'
import { StatusBadge } from '@/features/restaurants/components/StatusBadge'
import { getErrorMessage } from '@/services/apiClient'

export default function RestaurantListPage() {
  const { data, isPending, isError, error, refetch } = useMyRestaurants()

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-12 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Partner</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">My restaurants</h1>
        </div>
        <Link
          to="/partner/restaurants/new"
          className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark"
        >
          Register a restaurant
        </Link>
      </header>

      {isPending && (
        <div className="space-y-3" aria-busy="true" aria-label="Loading restaurants">
          <div className="h-24 animate-pulse rounded-card bg-secondary/5" />
          <div className="h-24 animate-pulse rounded-card bg-secondary/5" />
        </div>
      )}

      {isError && (
        <div className="flex flex-col items-start gap-3">
          <p role="alert" className="text-error">
            {getErrorMessage(error)}
          </p>
          <button type="button" onClick={() => void refetch()} className="rounded-lg border px-4 py-2 text-sm font-semibold">
            Try again
          </button>
        </div>
      )}

      {data && data.items.length === 0 && (
        <div className="rounded-card border border-dashed border-secondary/20 bg-surface p-10 text-center">
          <h2 className="text-lg font-bold">No restaurants yet</h2>
          <p className="mt-2 text-muted">Register your restaurant to start selling on ZOMIRA.</p>
        </div>
      )}

      {data && data.items.length > 0 && (
        <ul className="grid gap-4">
          {data.items.map((restaurant) => (
            <li key={restaurant.id}>
              <Link
                to={`/partner/restaurants/${restaurant.id}`}
                className="flex flex-wrap items-center justify-between gap-4 rounded-card bg-surface p-5 shadow-sm transition hover:shadow-md"
              >
                <div className="flex flex-col gap-1">
                  <span className="text-lg font-bold">{restaurant.name}</span>
                  <span className="text-sm text-muted">
                    {restaurant.city}, {restaurant.state} · {restaurant.my_role === 'owner' ? 'Owner' : restaurant.my_role}
                  </span>
                </div>
                <StatusBadge status={restaurant.status} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
