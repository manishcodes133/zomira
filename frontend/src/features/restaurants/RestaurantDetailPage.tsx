import { useMemo, type ReactNode } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, useParams } from 'react-router'
import { CatalogPicker } from '@/features/restaurants/components/CatalogPicker'
import { HoursEditor } from '@/features/restaurants/components/HoursEditor'
import { RestaurantFormFields } from '@/features/restaurants/components/RestaurantFormFields'
import { StatusBadge } from '@/features/restaurants/components/StatusBadge'
import {
  restaurantFormSchema,
  toRestaurantFormValues,
  toRestaurantInput,
  WEEKDAYS,
  type RestaurantFormValues,
} from '@/features/restaurants/schemas'
import { useCatalog, useRestaurant, useRestaurantMutations } from '@/features/restaurants/useRestaurants'
import { getErrorCode, getErrorDetails, getErrorMessage } from '@/services/apiClient'
import type { Restaurant, RestaurantStatus } from '@/types/restaurant'

export default function RestaurantDetailPage() {
  const { id = '' } = useParams()
  const query = useRestaurant(id)

  if (query.isPending) {
    return <PageMessage>Loading restaurant…</PageMessage>
  }
  if (query.isError) {
    return <PageMessage tone="error">{getErrorMessage(query.error)}</PageMessage>
  }
  return <RestaurantDetail key={query.data.id} restaurant={query.data} />
}

function RestaurantDetail({ restaurant }: { restaurant: Restaurant }) {
  const { categories, cuisines } = useCatalog()
  const mutations = useRestaurantMutations(restaurant.id)

  const canEdit = restaurant.my_role === 'owner' || restaurant.my_role === 'manager'
  const canSubmit = canEdit && (restaurant.status === 'draft' || restaurant.status === 'rejected')

  // Memoised so the form resets only when the server returns a new restaurant, not on every render.
  const formValues = useMemo(() => toRestaurantFormValues(restaurant), [restaurant])
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RestaurantFormValues>({ resolver: zodResolver(restaurantFormSchema), values: formValues })

  const saveProfile = handleSubmit(async (values) => {
    await mutations.update.mutateAsync(toRestaurantInput(values))
  })

  // Catalog pickers remount when the saved selection changes, which clears their local edits.
  const categoryKey = restaurant.categories.map((item) => item.id).sort().join(',')
  const cuisineKey = restaurant.cuisines.map((item) => item.id).sort().join(',')

  const missing = missingItems(mutations.submit.error)

  return (
    <section className="mx-auto flex max-w-4xl flex-col gap-8 px-4 py-12 sm:px-6">
      <nav aria-label="Breadcrumb" className="text-sm text-muted">
        <Link to="/partner/restaurants" className="font-semibold text-primary-dark hover:underline">
          My restaurants
        </Link>{' '}
        / {restaurant.name}
      </nav>

      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-2">
          <h1 className="text-3xl font-extrabold tracking-tight">{restaurant.name}</h1>
          <p className="text-sm text-muted">
            {restaurant.address_line1}, {restaurant.city}
          </p>
        </div>
        <StatusBadge status={restaurant.status} />
      </header>

      <StatusBanner restaurant={restaurant} canEdit={canEdit} />

      <Section title="Menu">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <p className="text-sm text-muted">Categories, dishes, photos, variants, add-ons and stock.</p>
          <Link
            to={`/partner/restaurants/${restaurant.id}/menu`}
            className="rounded-lg border border-primary px-4 py-2 text-sm font-semibold text-primary-dark hover:bg-primary/5"
          >
            {canEdit ? "Manage menu" : "View menu"}
          </Link>
        </div>
      </Section>

      <Section title="Orders">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <p className="text-sm text-muted">Accept and prepare incoming orders, and see how the restaurant is doing.</p>
          <div className="flex gap-2">
            <Link
              to={`/partner/restaurants/${restaurant.id}/orders`}
              className="rounded-lg border border-primary px-4 py-2 text-sm font-semibold text-primary-dark hover:bg-primary/5"
            >
              Live orders
            </Link>
            <Link
              to={`/partner/restaurants/${restaurant.id}/dashboard`}
              className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background"
            >
              Dashboard
            </Link>
          </div>
        </div>
      </Section>

      {canSubmit && (
        <Section title="Submit for review">
          <p className="text-sm text-muted">
            Submit once the profile, hours, categories, cuisines, description and FSSAI licence are complete.
          </p>
          {mutations.submit.isError && (
            <div role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
              <p>{getErrorMessage(mutations.submit.error)}</p>
              {getErrorCode(mutations.submit.error) === 'restaurant_incomplete' && missing.length > 0 && (
                <ul className="mt-2 list-inside list-disc">
                  {missing.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => mutations.submit.mutate()}
              disabled={mutations.submit.isPending}
              className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
            >
              {mutations.submit.isPending ? 'Submitting…' : 'Submit for review'}
            </button>
          </div>
        </Section>
      )}

      {restaurant.status === 'approved' && canEdit && (
        <Section title="Orders">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-muted">
              {restaurant.is_accepting_orders
                ? 'Your restaurant is accepting orders.'
                : 'Your restaurant is paused and not accepting orders.'}
            </p>
            <button
              type="button"
              onClick={() => mutations.setAvailability.mutate(!restaurant.is_accepting_orders)}
              disabled={mutations.setAvailability.isPending}
              className="rounded-lg border border-primary px-4 py-2 text-sm font-semibold text-primary-dark hover:bg-primary/5 disabled:opacity-60"
            >
              {restaurant.is_accepting_orders ? 'Pause orders' : 'Start accepting orders'}
            </button>
          </div>
          {mutations.setAvailability.isError && (
            <p role="alert" className="text-sm text-error">
              {getErrorMessage(mutations.setAvailability.error)}
            </p>
          )}
        </Section>
      )}

      <Section title="Profile">
        {!canEdit && <p className="text-sm text-muted">You can view this restaurant. Only owners and managers can change it.</p>}
        <form onSubmit={(event) => void saveProfile(event)} noValidate className="flex flex-col gap-6">
          <fieldset disabled={!canEdit} className="min-w-0">
            <RestaurantFormFields register={register} errors={errors} />
          </fieldset>
          {mutations.update.isError && (
            <p role="alert" className="text-sm text-error">
              {getErrorMessage(mutations.update.error)}
            </p>
          )}
          {canEdit && (
            <div className="flex items-center justify-end gap-4">
              {mutations.update.isSuccess && !mutations.update.isPending && (
                <p className="text-sm text-success">Saved.</p>
              )}
              <button
                type="submit"
                disabled={mutations.update.isPending}
                className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
              >
                {mutations.update.isPending ? 'Saving…' : 'Save profile'}
              </button>
            </div>
          )}
        </form>
      </Section>

      <Section title="Opening hours">
        {canEdit ? (
          <>
            <HoursEditor
              hours={restaurant.operating_hours}
              saving={mutations.saveHours.isPending}
              onSave={(days) => mutations.saveHours.mutateAsync(days)}
            />
            {mutations.saveHours.isError && (
              <p role="alert" className="text-sm text-error">
                {getErrorMessage(mutations.saveHours.error)}
              </p>
            )}
          </>
        ) : (
          <ReadOnlyHours restaurant={restaurant} />
        )}
      </Section>

      <Section title="Cuisines and categories">
        {canEdit ? (
          <div className="flex flex-col gap-8">
            <CatalogPicker
              key={`categories-${categoryKey}`}
              legend="Categories"
              options={categories.data}
              selected={restaurant.categories}
              saving={mutations.saveCategories.isPending}
              onSave={(ids) => mutations.saveCategories.mutateAsync(ids)}
            />
            <CatalogPicker
              key={`cuisines-${cuisineKey}`}
              legend="Cuisines"
              options={cuisines.data}
              selected={restaurant.cuisines}
              saving={mutations.saveCuisines.isPending}
              onSave={(ids) => mutations.saveCuisines.mutateAsync(ids)}
            />
          </div>
        ) : (
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="font-semibold">Categories</dt>
              <dd className="text-muted">{restaurant.categories.map((item) => item.name).join(', ') || 'None selected'}</dd>
            </div>
            <div>
              <dt className="font-semibold">Cuisines</dt>
              <dd className="text-muted">{restaurant.cuisines.map((item) => item.name).join(', ') || 'None selected'}</dd>
            </div>
          </dl>
        )}
      </Section>
    </section>
  )
}

function StatusBanner({ restaurant, canEdit }: { restaurant: Restaurant; canEdit: boolean }) {
  const message = bannerMessage(restaurant.status, canEdit)
  const tone = restaurant.status === 'rejected' || restaurant.status === 'suspended' ? 'error' : 'info'
  return (
    <div
      role="status"
      className={`flex flex-col gap-1 rounded-lg px-4 py-3 text-sm ${
        tone === 'error' ? 'bg-error/10 text-error' : 'bg-primary/10 text-secondary'
      }`}
    >
      <p>{message}</p>
      {(restaurant.status === 'rejected' || restaurant.status === 'suspended') && restaurant.rejection_reason && (
        <p className="font-semibold">Reason: {restaurant.rejection_reason}</p>
      )}
    </div>
  )
}

function bannerMessage(status: RestaurantStatus, canEdit: boolean): string {
  switch (status) {
    case 'draft':
      return canEdit ? 'Draft. Complete the details below, then submit for review.' : 'Draft. The owner has not submitted this restaurant yet.'
    case 'pending_approval':
      return 'Submitted. ZOMIRA is reviewing this restaurant. Editing the profile will send it back into review.'
    case 'approved':
      return 'Approved. Changes to legal details (name, address, FSSAI, GSTIN) send the restaurant back into review.'
    case 'rejected':
      return 'Changes requested by ZOMIRA. Update the details below and resubmit.'
    case 'suspended':
      return 'This restaurant is suspended and cannot take orders. Contact ZOMIRA support for next steps.'
  }
}

function ReadOnlyHours({ restaurant }: { restaurant: Restaurant }) {
  return (
    <ol className="divide-y divide-secondary/10 text-sm">
      {WEEKDAYS.map((day, index) => {
        const entry = restaurant.operating_hours.find((item) => item.day_of_week === index)
        const text = !entry
          ? 'Not set'
          : entry.is_closed
            ? 'Closed'
            : `${entry.opens_at?.slice(0, 5)} to ${entry.closes_at?.slice(0, 5)}`
        return (
          <li key={day} className="flex justify-between py-2">
            <span className="font-semibold">{day}</span>
            <span className="text-muted">{text}</span>
          </li>
        )
      })}
    </ol>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4 rounded-card bg-surface p-6 shadow-sm">
      <h2 className="text-xl font-bold">{title}</h2>
      {children}
    </section>
  )
}

function PageMessage({ children, tone }: { children: ReactNode; tone?: 'error' }) {
  return (
    <section className="mx-auto max-w-3xl px-4 py-16">
      <p role={tone === 'error' ? 'alert' : undefined} className={tone === 'error' ? 'text-error' : 'text-muted'}>
        {children}
      </p>
    </section>
  )
}

/** Reads the `missing` list the API attaches to restaurant_incomplete (422) responses. */
function missingItems(error: unknown): string[] {
  const details = getErrorDetails(error)
  if (details && typeof details === 'object' && 'missing' in details && Array.isArray(details.missing)) {
    return details.missing.map(String)
  }
  return []
}
