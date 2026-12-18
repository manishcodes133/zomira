import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { useCreateRestaurant } from '@/features/restaurants/useRestaurants'
import { RestaurantFormFields } from '@/features/restaurants/components/RestaurantFormFields'
import {
  restaurantFormSchema,
  toRestaurantInput,
  type RestaurantFormValues,
} from '@/features/restaurants/schemas'
import { getErrorMessage } from '@/services/apiClient'

const EMPTY_FORM: RestaurantFormValues = {
  name: '',
  description: '',
  phone: '',
  email: '',
  address_line1: '',
  address_line2: '',
  city: '',
  state: '',
  postal_code: '',
  price_category: '2',
  avg_prep_time_minutes: '30',
  min_order_amount: '0',
  fssai_license_number: '',
  gst_number: '',
}

export default function NewRestaurantPage() {
  const navigate = useNavigate()
  const create = useCreateRestaurant()
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RestaurantFormValues>({ resolver: zodResolver(restaurantFormSchema), defaultValues: EMPTY_FORM })

  const onSubmit = handleSubmit(async (values) => {
    const created = await create.mutateAsync(toRestaurantInput(values))
    navigate(`/partner/restaurants/${created.id}`, { replace: true })
  })

  return (
    <section className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-12 sm:px-6">
      <nav aria-label="Breadcrumb" className="text-sm text-muted">
        <Link to="/partner/restaurants" className="font-semibold text-primary-dark hover:underline">
          My restaurants
        </Link>{' '}
        / New
      </nav>

      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-extrabold tracking-tight">Register your restaurant</h1>
        <p className="text-muted">
          Save the basics now. Add hours, cuisines and licence details, then submit for ZOMIRA review.
        </p>
      </header>

      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-6 rounded-card bg-surface p-6 shadow-sm">
        {create.isError && (
          <p role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
            {getErrorMessage(create.error)}
          </p>
        )}
        <RestaurantFormFields register={register} errors={errors} />
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isSubmitting || create.isPending}
            className="rounded-lg bg-primary px-5 py-3 font-semibold text-white transition hover:bg-primary-dark disabled:opacity-60"
          >
            {create.isPending ? 'Saving…' : 'Save and continue'}
          </button>
        </div>
      </form>
    </section>
  )
}
