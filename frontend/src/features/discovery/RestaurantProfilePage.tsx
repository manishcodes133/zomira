import { isAxiosError } from 'axios'
import { useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router'
import { FavouriteButton } from '@/features/discovery/components/FavouriteButton'
import { FoodTypeMarker } from '@/features/discovery/components/FoodTypeMarker'
import { AddToCartDialog } from '@/features/cart/components/AddToCartDialog'
import { useCurrentUser } from '@/features/auth/useAuth'
import { OpenBadge } from '@/features/discovery/components/RestaurantCard'
import { RestaurantAvatar } from '@/features/discovery/components/RestaurantAvatar'
import { PRICE_LABELS } from '@/features/discovery/filters'
import { useRestaurantDetail } from '@/features/discovery/useDiscovery'
import { getErrorMessage } from '@/services/apiClient'
import type { MenuItem } from '@/types/menu'
import type { OperatingHours, RestaurantDetail } from '@/types/discovery'
import { formatRupees } from '@/utils/money'

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

/** Public restaurant page at /restaurants/:slug. Read-only: customers see the menu, sold-out state and hours. */
export default function RestaurantProfilePage() {
  const { slug = '' } = useParams()
  const { data, isPending, isError, error, refetch } = useRestaurantDetail(slug)

  if (isPending) {
    return (
      <div className="mx-auto max-w-5xl space-y-4 px-4 py-10" aria-busy="true" aria-label="Loading restaurant">
        <div className="h-10 w-1/2 animate-pulse rounded bg-secondary/10" />
        <div className="h-64 animate-pulse rounded-card bg-secondary/5" />
      </div>
    )
  }

  if (isError) {
    const notFound = isAxiosError(error) && error.response?.status === 404
    return (
      <section className="mx-auto flex max-w-md flex-col items-center gap-4 px-4 py-24 text-center">
        <h1 className="text-2xl font-bold">{notFound ? 'Restaurant not found' : 'Something went wrong'}</h1>
        <p role="alert" className="text-muted">
          {notFound ? 'This restaurant is not available right now.' : getErrorMessage(error)}
        </p>
        {!notFound && (
          <button
            type="button"
            onClick={() => void refetch()}
            className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background"
          >
            Try again
          </button>
        )}
      </section>
    )
  }

  return <RestaurantContent restaurant={data} />
}

function RestaurantContent({ restaurant }: { restaurant: RestaurantDetail }) {
  const address = [restaurant.address_line1, restaurant.address_line2, restaurant.city, restaurant.state, restaurant.postal_code]
    .filter(Boolean)
    .join(', ')
  const navigate = useNavigate()
  const location = useLocation()
  const { data: user } = useCurrentUser()
  const [dish, setDish] = useState<MenuItem | null>(null)

  // Visitors are sent to sign in and return here. Signed-in customers get the options dialog.
  const onAdd = (item: MenuItem) => {
    if (!user) {
      navigate('/login', { state: { from: location.pathname + location.search } })
      return
    }
    setDish(item)
  }

  return (
    <article className="mx-auto flex max-w-5xl flex-col gap-10 px-4 py-10 sm:px-6">
      <header className="flex flex-col gap-6 md:flex-row md:items-start">
        <RestaurantAvatar name={restaurant.name} className="size-28 shrink-0 rounded-card text-4xl" />
        <div className="flex flex-1 flex-col gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-3xl font-extrabold tracking-tight">{restaurant.name}</h1>
            <OpenBadge open={restaurant.is_open_now} />
          </div>
          {restaurant.cuisines.length > 0 && (
            <p className="text-muted">{restaurant.cuisines.map((cuisine) => cuisine.name).join(', ')}</p>
          )}
          {restaurant.description && <p className="max-w-2xl">{restaurant.description}</p>}
          <dl className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            <Stat label="Price" value={PRICE_LABELS[restaurant.price_category]} />
            <Stat label="Prep time" value={`${restaurant.avg_prep_time_minutes} min`} />
            <Stat label="Minimum order" value={formatRupees(restaurant.min_order_amount)} />
          </dl>
        </div>
        <FavouriteButton restaurantId={restaurant.id} saved={restaurant.is_favourite ?? false} />
      </header>

      <div className="grid gap-10 lg:grid-cols-[1fr_280px]">
        <section aria-labelledby="menu-heading" className="flex flex-col gap-8">
          <h2 id="menu-heading" className="text-2xl font-bold">
            Menu
          </h2>
          {restaurant.menu.categories.length === 0 && <p className="text-muted">This restaurant has not published its menu yet.</p>}

          {restaurant.menu.categories.length > 1 && (
            <nav aria-label="Menu categories" className="flex flex-wrap gap-2">
              {restaurant.menu.categories.map((category) => (
                <a
                  key={category.id}
                  href={`#menu-${category.id}`}
                  className="rounded-full border border-secondary/20 px-3 py-1 text-sm font-semibold hover:bg-background"
                >
                  {category.name}
                </a>
              ))}
            </nav>
          )}

          {restaurant.menu.categories.map((category) => (
            <section key={category.id} id={`menu-${category.id}`} aria-labelledby={`cat-${category.id}`} className="flex scroll-mt-20 flex-col gap-3">
              <h3 id={`cat-${category.id}`} className="text-lg font-bold">
                {category.name}
              </h3>
              {category.items.length === 0 && <p className="text-sm text-muted">No dishes in this category yet.</p>}
              <ul className="divide-y divide-secondary/10 rounded-card border border-secondary/10 bg-surface">
                {category.items.map((item) => (
                  <DishRow key={item.id} item={item} onAdd={() => onAdd(item)} />
                ))}
              </ul>
            </section>
          ))}
        </section>

        <aside className="flex flex-col gap-6">
          <section aria-labelledby="hours-heading" className="rounded-card border border-secondary/10 bg-surface p-5">
            <h2 id="hours-heading" className="text-lg font-bold">
              Opening hours
            </h2>
            <HoursTable hours={restaurant.operating_hours} />
          </section>
          <section aria-labelledby="contact-heading" className="rounded-card border border-secondary/10 bg-surface p-5 text-sm">
            <h2 id="contact-heading" className="text-lg font-bold">
              Contact
            </h2>
            <p className="mt-2 text-muted">{address}</p>
            <p className="mt-2">
              <a href={`tel:${restaurant.phone}`} className="font-semibold text-primary-dark underline underline-offset-4">
                {restaurant.phone}
              </a>
            </p>
          </section>
        </aside>
      </div>

      <AddToCartDialog dish={dish} restaurantName={restaurant.name} onClose={() => setDish(null)} />
    </article>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-1.5">
      <dt className="text-muted">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  )
}

function DishRow({ item, onAdd }: { item: MenuItem; onAdd: () => void }) {
  const soldOut = !item.orderable
  return (
    <li className="flex gap-4 p-4">
      <div className="flex flex-1 flex-col gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <FoodTypeMarker foodType={item.food_type} />
          <h4 className={soldOut ? 'font-semibold text-muted' : 'font-semibold'}>{item.name}</h4>
          {soldOut && (
            <span className="rounded-full bg-error/10 px-2 py-0.5 text-xs font-semibold text-error">
              {item.is_available ? 'Sold out' : 'Unavailable'}
            </span>
          )}
        </div>
        {item.description && <p className="text-sm text-muted">{item.description}</p>}
        {item.variants.length > 0 && (
          <p className="text-sm text-muted">
            Sizes:{' '}
            {item.variants
              .map((variant) => `${variant.name}${Number(variant.price_delta) ? ` (+${formatRupees(variant.price_delta)})` : ''}`)
              .join(', ')}
          </p>
        )}
        {item.addon_groups.map((group) => (
          <p key={group.id} className="text-sm text-muted">
            {group.name}
            {group.max_select > 0 && ` (choose up to ${group.max_select})`}:{' '}
            {group.addons.map((addon) => `${addon.name} (+${formatRupees(addon.price)})`).join(', ')}
          </p>
        ))}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-2">
        <span className="font-semibold">
          {item.variants.length > 0 ? 'from ' : ''}
          {formatRupees(item.base_price)}
        </span>
        {item.image_url && <img src={item.image_url} alt="" loading="lazy" className="size-20 rounded-lg object-cover" />}
        {!soldOut && (
          <button
            type="button"
            onClick={onAdd}
            aria-label={`Add ${item.name} to cart`}
            className="rounded-lg border border-primary px-3.5 py-1.5 text-sm font-semibold text-primary-dark hover:bg-primary/5"
          >
            Add
          </button>
        )}
      </div>
    </li>
  )
}

function HoursTable({ hours }: { hours: OperatingHours[] }) {
  const byDay = new Map(hours.map((entry) => [entry.day_of_week, entry]))
  return (
    <table className="mt-3 w-full text-sm">
      <tbody>
        {DAYS.map((day, index) => {
          const entry = byDay.get(index)
          return (
            <tr key={day} className="border-t border-secondary/10 first:border-t-0">
              <th scope="row" className="py-2 text-left font-medium">
                {day}
              </th>
              <td className="py-2 text-right text-muted">
                {!entry || entry.is_closed || !entry.opens_at || !entry.closes_at ? 'Closed' : `${entry.opens_at} – ${entry.closes_at}`}
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
