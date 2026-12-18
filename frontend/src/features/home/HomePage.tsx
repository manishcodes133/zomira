import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { RestaurantCard } from '@/features/discovery/components/RestaurantCard'
import { useHome } from '@/features/discovery/useDiscovery'
import { getErrorMessage } from '@/services/apiClient'
import type { CategoryTile, RestaurantCard as Card } from '@/types/discovery'

/** Public homepage: search, categories, cuisines, open now and newly added restaurants. */
export default function HomePage() {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const { data, isPending, isError, error, refetch, isFetching } = useHome()

  const onSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = query.trim()
    navigate(trimmed ? `/restaurants?q=${encodeURIComponent(trimmed)}` : '/restaurants')
  }

  return (
    <div className="flex flex-col gap-14 pb-16">
      <section className="bg-gradient-to-b from-primary/10 to-transparent px-4 py-16 sm:px-6">
        <div className="mx-auto flex max-w-3xl flex-col items-center gap-6 text-center">
          <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
            Cravings deserve <span className="text-primary">better.</span>
          </h1>
          <p className="text-lg text-muted">Find restaurants and dishes you will love, then order them.</p>
          <form onSubmit={onSearch} role="search" className="flex w-full max-w-xl gap-2">
            <label className="sr-only" htmlFor="home-search">
              Search restaurants, dishes or cuisines
            </label>
            <input
              id="home-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              maxLength={100}
              placeholder="Search restaurants, dishes or cuisines"
              className="min-w-0 flex-1 rounded-lg border border-secondary/20 bg-surface px-4 py-3 text-base"
            />
            <button type="submit" className="rounded-lg bg-primary px-5 py-3 font-semibold text-white hover:bg-primary-dark">
              Search
            </button>
          </form>
        </div>
      </section>

      {isPending && (
        <div className="mx-auto w-full max-w-6xl space-y-4 px-4 sm:px-6" aria-busy="true" aria-label="Loading restaurants">
          <div className="h-8 w-1/3 animate-pulse rounded bg-secondary/10" />
          <div className="h-40 animate-pulse rounded-card bg-secondary/5" />
        </div>
      )}

      {isError && (
        <div className="mx-auto flex max-w-md flex-col items-center gap-3 px-4 text-center">
          <p role="alert" className="text-error">
            {getErrorMessage(error)}
          </p>
          <button
            type="button"
            onClick={() => void refetch()}
            disabled={isFetching}
            className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-60"
          >
            Try again
          </button>
        </div>
      )}

      {data && (
        <>
          <TileSection title="Categories" tiles={data.categories} param="category" />
          <TileSection title="Cuisines" tiles={data.cuisines} param="cuisine" />
          <CardSection title="Open now" restaurants={data.open_now} />
          <CardSection title="Newly added" restaurants={data.newly_added} />
        </>
      )}
    </div>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={`section-${title.replace(/\s+/g, '-').toLowerCase()}`} className="mx-auto w-full max-w-6xl px-4 sm:px-6">
      <h2 id={`section-${title.replace(/\s+/g, '-').toLowerCase()}`} className="mb-5 text-2xl font-bold">
        {title}
      </h2>
      {children}
    </section>
  )
}

function TileSection({ title, tiles, param }: { title: string; tiles: CategoryTile[]; param: 'category' | 'cuisine' }) {
  if (tiles.length === 0) return null
  return (
    <Section title={title}>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
        {tiles.map((tile) => (
          <li key={tile.id}>
            <Link
              to={`/restaurants?${param}=${encodeURIComponent(tile.slug)}`}
              className="flex h-full flex-col gap-1 rounded-card border border-secondary/10 bg-surface p-4 hover:border-primary/40 hover:shadow-sm"
            >
              <span className="font-semibold">{tile.name}</span>
              <span className="text-sm text-muted">
                {tile.restaurant_count} {tile.restaurant_count === 1 ? 'restaurant' : 'restaurants'}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </Section>
  )
}

function CardSection({ title, restaurants }: { title: string; restaurants: Card[] }) {
  if (restaurants.length === 0) return null
  return (
    <Section title={title}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {restaurants.map((restaurant) => (
          <RestaurantCard key={restaurant.id} restaurant={restaurant} />
        ))}
      </div>
      <p className="mt-4 text-sm">
        <Link to="/restaurants" className="font-semibold text-primary-dark underline underline-offset-4">
          See all restaurants
        </Link>
      </p>
    </Section>
  )
}
