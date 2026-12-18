import { useSearchParams } from 'react-router'
import { useCatalog } from '@/features/restaurants/useRestaurants'
import { FilterBar, type FilterUpdate } from '@/features/discovery/components/FilterBar'
import { RestaurantCard } from '@/features/discovery/components/RestaurantCard'
import { filtersFromParams, paramsFromFilters } from '@/features/discovery/filters'
import { SEARCH_PAGE_SIZE, useRestaurantSearch } from '@/features/discovery/useDiscovery'
import { getErrorMessage } from '@/services/apiClient'

/** Public listing at /restaurants. Every filter is in the URL; changing one returns to page 1. */
export default function RestaurantsPage() {
  const [params, setParams] = useSearchParams()
  const filters = filtersFromParams(params)
  const page = Math.max(1, Number(params.get('page')) || 1)
  const offset = (page - 1) * SEARCH_PAGE_SIZE

  const { categories, cuisines } = useCatalog()
  const search = useRestaurantSearch(filters, offset)

  // Filter changes reset to page 1 because the page number is not part of the filter params.
  const applyFilters = (update: FilterUpdate) => {
    setParams((previous) => paramsFromFilters(update(filtersFromParams(previous))), { replace: true })
  }

  const goToPage = (nextPage: number) => {
    const nextParams = paramsFromFilters(filters)
    if (nextPage > 1) nextParams.set('page', String(nextPage))
    setParams(nextParams)
    window.scrollTo({ top: 0 })
  }

  const data = search.data
  const totalPages = data ? Math.max(1, Math.ceil(data.total / SEARCH_PAGE_SIZE)) : 1

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6">
      <header className="flex flex-col gap-1">
        <h1 className="text-3xl font-extrabold tracking-tight">Restaurants</h1>
        <p className="text-muted">Order from approved restaurants near you.</p>
      </header>

      <FilterBar
        filters={filters}
        cuisines={cuisines.data ?? []}
        categories={categories.data ?? []}
        onChange={applyFilters}
      />

      {search.isPending && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading restaurants">
          {Array.from({ length: 6 }, (_, index) => (
            <div key={index} className="h-56 animate-pulse rounded-card bg-secondary/5" />
          ))}
        </div>
      )}

      {search.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(search.error)}
        </p>
      )}

      {data && data.items.length === 0 && (
        <div className="rounded-card border border-dashed border-secondary/20 px-6 py-16 text-center">
          <h2 className="text-lg font-bold">No restaurants match these filters</h2>
          <p className="mt-1 text-muted">Try removing a filter or searching for something else.</p>
        </div>
      )}

      {data && data.items.length > 0 && (
        <>
          <p className="text-sm text-muted" role="status">
            {data.total} {data.total === 1 ? 'restaurant' : 'restaurants'}
          </p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy={search.isFetching}>
            {data.items.map((restaurant) => (
              <RestaurantCard key={restaurant.id} restaurant={restaurant} />
            ))}
          </div>
          {totalPages > 1 && (
            <nav aria-label="Pagination" className="flex items-center justify-center gap-4">
              <button
                type="button"
                onClick={() => goToPage(page - 1)}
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
                onClick={() => goToPage(page + 1)}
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
