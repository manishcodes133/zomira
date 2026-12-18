import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { TextField } from '@/components/forms/TextField'
import { newItemSchema, toMoney, type NewItemValues } from '@/features/menu/schemas'
import type { MenuMutations } from '@/features/menu/useMenu'
import { getErrorMessage } from '@/services/apiClient'

/** Quick add: name, type and price. Details, photo and options are edited in the side panel. */
export function AddDishForm({ categoryId, mutations }: { categoryId: string; mutations: MenuMutations }) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<NewItemValues>({ resolver: zodResolver(newItemSchema), defaultValues: { name: '', food_type: 'veg', base_price: '' } })

  const submit = handleSubmit(async (values) => {
    await mutations.createItem.mutateAsync({
      food_category_id: categoryId,
      name: values.name,
      description: null,
      food_type: values.food_type,
      base_price: toMoney(values.base_price),
      is_available: true,
      sort_order: 0,
    })
    reset({ name: '', food_type: 'veg', base_price: '' })
  })

  return (
    <form
      onSubmit={(event) => void submit(event)}
      noValidate
      aria-label="Add a dish"
      className="grid gap-3 rounded-lg bg-background p-4 sm:grid-cols-[2fr_1fr_1fr_auto] sm:items-end"
    >
      <TextField label="Dish name" error={errors.name?.message} {...register('name')} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`food-type-${categoryId}`} className="text-sm font-semibold">
          Type
        </label>
        <select
          id={`food-type-${categoryId}`}
          className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5"
          {...register('food_type')}
        >
          <option value="veg">Veg</option>
          <option value="non_veg">Non-veg</option>
          <option value="egg">Egg</option>
        </select>
      </div>
      <TextField label="Price (₹)" inputMode="decimal" error={errors.base_price?.message} {...register('base_price')} />
      <button
        type="submit"
        disabled={mutations.createItem.isPending}
        className="rounded-lg bg-primary px-4 py-2.5 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
      >
        {mutations.createItem.isPending ? 'Adding…' : 'Add dish'}
      </button>
      {mutations.createItem.isError && (
        <p role="alert" className="text-sm text-error sm:col-span-4">
          {getErrorMessage(mutations.createItem.error)}
        </p>
      )}
    </form>
  )
}
