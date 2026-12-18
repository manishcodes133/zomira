import { Link } from 'react-router'
import { PRICE_LABELS } from '@/features/discovery/filters'
import { RestaurantAvatar } from '@/features/discovery/components/RestaurantAvatar'
import { FavouriteButton } from '@/features/discovery/components/FavouriteButton'
import type { RestaurantCard as Card } from '@/types/discovery'

export function RestaurantCard({ restaurant }: { restaurant: Card }) {
  const cuisines = restaurant.cuisines.map((cuisine) => cuisine.name).join(', ')
  return (
    <article className="group relative flex flex-col overflow-hidden rounded-card border border-secondary/10 bg-surface shadow-sm transition hover:shadow-md">
      <Link to={`/restaurants/${restaurant.slug}`} className="flex flex-1 flex-col focus-visible:outline-2">
        <RestaurantAvatar name={restaurant.name} className="h-28 w-full" />
        <div className="flex flex-1 flex-col gap-2 p-4">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-lg font-bold leading-tight group-hover:text-primary-dark">{restaurant.name}</h3>
            <OpenBadge open={restaurant.is_open_now} />
          </div>
          <p className="line-clamp-1 text-sm text-muted">{cuisines || restaurant.city}</p>
          <p className="mt-auto flex flex-wrap gap-x-3 text-sm text-muted">
            <span>{PRICE_LABELS[restaurant.price_category]}</span>
            <span>{restaurant.avg_prep_time_minutes} min</span>
            <span>Min ₹{restaurant.min_order_amount}</span>
          </p>
        </div>
      </Link>
      {restaurant.is_favourite !== null && (
        <div className="absolute right-3 top-3">
          <FavouriteButton restaurantId={restaurant.id} saved={restaurant.is_favourite} />
        </div>
      )}
    </article>
  )
}

export function OpenBadge({ open }: { open: boolean }) {
  return (
    <span
      className={
        open
          ? 'shrink-0 rounded-full bg-success/10 px-2 py-0.5 text-xs font-semibold text-success'
          : 'shrink-0 rounded-full bg-secondary/5 px-2 py-0.5 text-xs font-semibold text-muted'
      }
    >
      {open ? 'Open now' : 'Closed'}
    </span>
  )
}
