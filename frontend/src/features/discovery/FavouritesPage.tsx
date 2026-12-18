import { Link } from 'react-router'
import { RestaurantCard } from '@/features/discovery/components/RestaurantCard'
import { SEARCH_PAGE_SIZE, useFavourites } from '@/features/discovery/useDiscovery'
import { getErrorMessage } from '@/services/apiClient'
import { useState } from 'react'

/** Saved restaurants at /account/favourites. Rendered inside ProtectedRoute. */
export default function FavouritesPage() {
  const [page, setPage] = useState(1)
  const offset = (page - 1) * SEARCH_PAGE_SIZE
  const { data, isPending, isError, error } = useFavourites(offset)
  const totalPages = data ? Math.max(1, Math.ceil(data.total / SEARCH_PAGE_SIZE)) : 1

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight">Saved restaurants</h1>
        <p className="mt-1 text-muted">Restaurants you have saved with the heart button.</p>
      </header>

      {isPending && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading saved restaurants">
          <div className="h-56 animate-pulse rounded-card bg-secondary/5" />
        </div>
      )}

      {isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(error)}
        </p>
      )}

      {data && data.items.length === 0 && (
        <div className="rounded-card border border-dashed border-secondary/20 px-6 py-16 text-center">
          <h2 className="text-lg font-bold">Nothing saved yet</h2>
          <p className="mt-1 text-muted">Tap the heart on a restaurant to keep it here.</p>
          <Link to="/restaurants" className="mt-4 inline-block font-semibold text-primary-dark underline underline-offset-4">
            Browse restaurants
          </Link>
        </div>
      )}

      {data && data.items.length > 0 && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((restaurant) => (
              <RestaurantCard key={restaurant.id} restaurant={restaurant} />
            ))}
          </div>
          {totalPages > 1 && (
            <nav aria-label="Pagination" className="flex items-center justify-center gap-4">
              <button
                type="button"
                onClick={() => setPage((current) => current - 1)}
                disabled={page <= 1}
                className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-40"
              >
                Previous
              </button>
              <span className="text-sm text-muted">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                onClick={() => setPage((current) => current + 1)}
                disabled={page >= totalPages}
                className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-40"
              >
                Next
              </button>
            </nav>
          )}
        </>
      )}
    </section>
  )
}
