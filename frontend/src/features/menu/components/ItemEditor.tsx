import { useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm, useWatch } from 'react-hook-form'
import { TextField } from '@/components/forms/TextField'
import { OptionsEditor } from '@/features/menu/components/OptionsEditor'
import {
  ACCEPTED_IMAGE_TYPES,
  itemFormSchema,
  MAX_IMAGE_BYTES,
  stockSchema,
  toMoney,
  type ItemFormValues,
  type StockFormValues,
} from '@/features/menu/schemas'
import type { MenuMutations } from '@/features/menu/useMenu'
import { getErrorMessage } from '@/services/apiClient'
import type { FoodType, MenuCategoryHeader, MenuItem } from '@/types/menu'

interface Props {
  item: MenuItem
  categories: MenuCategoryHeader[]
  mutations: MenuMutations
  onClose: () => void
}

const FOOD_TYPE_LABELS: Record<FoodType, string> = { veg: 'Veg', non_veg: 'Non-veg', egg: 'Egg' }

/** Side panel for one menu item: details, image, stock, and its variants and add-ons. */
export function ItemEditor({ item, categories, mutations, onClose }: Props) {
  return (
    <aside aria-label={`Edit ${item.name}`} className="flex flex-col gap-6 rounded-card bg-surface p-6 shadow-sm">
      <header className="flex items-start justify-between gap-4">
        <h2 className="text-xl font-bold">{item.name}</h2>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg border border-secondary/20 px-3 py-1.5 text-sm font-semibold hover:bg-background"
        >
          Close
        </button>
      </header>

      <DetailsForm item={item} categories={categories} mutations={mutations} />
      <ImageSection item={item} mutations={mutations} />
      <StockSection item={item} mutations={mutations} />
      <OptionsEditor item={item} mutations={mutations} />

      <DeleteItem item={item} mutations={mutations} onDeleted={onClose} />
    </aside>
  )
}

function DetailsForm({
  item,
  categories,
  mutations,
}: {
  item: MenuItem
  categories: MenuCategoryHeader[]
  mutations: MenuMutations
}) {
  // Memoised so the form resets only when the server returns a new item, not on every render.
  const values = useMemo<ItemFormValues>(
    () => ({
      food_category_id: item.food_category_id,
      name: item.name,
      description: item.description ?? '',
      food_type: item.food_type,
      base_price: item.base_price,
      is_available: item.is_available,
    }),
    [item],
  )
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ItemFormValues>({ resolver: zodResolver(itemFormSchema), values })

  const save = handleSubmit(async (form) => {
    await mutations.updateItem.mutateAsync({
      itemId: item.id,
      input: {
        food_category_id: form.food_category_id,
        name: form.name,
        description: form.description || null,
        food_type: form.food_type,
        base_price: toMoney(form.base_price),
        is_available: form.is_available,
      },
    })
  })

  return (
    <form onSubmit={(event) => void save(event)} noValidate className="flex flex-col gap-4" aria-label="Dish details">
      <TextField label="Dish name" error={errors.name?.message} {...register('name')} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="item-description" className="text-sm font-semibold">
          Description
        </label>
        <textarea
          id="item-description"
          rows={3}
          className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5 outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
          {...register('description')}
        />
        {errors.description && <p className="text-sm text-error">{errors.description.message}</p>}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="item-category" className="text-sm font-semibold">
            Category
          </label>
          <select
            id="item-category"
            className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5"
            {...register('food_category_id')}
          >
            {categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor="item-food-type" className="text-sm font-semibold">
            Food type
          </label>
          <select
            id="item-food-type"
            className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5"
            {...register('food_type')}
          >
            {(Object.keys(FOOD_TYPE_LABELS) as FoodType[]).map((value) => (
              <option key={value} value={value}>
                {FOOD_TYPE_LABELS[value]}
              </option>
            ))}
          </select>
        </div>
        <TextField
          label="Base price (₹)"
          inputMode="decimal"
          error={errors.base_price?.message}
          {...register('base_price')}
        />
        <label className="flex items-center gap-3 self-end text-sm font-semibold">
          <input type="checkbox" className="size-4 accent-primary" {...register('is_available')} />
          Available for ordering
        </label>
      </div>
      {mutations.updateItem.isError && (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(mutations.updateItem.error)}
        </p>
      )}
      <div className="flex justify-end">
        <button
          type="submit"
          disabled={mutations.updateItem.isPending}
          className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
        >
          {mutations.updateItem.isPending ? 'Saving…' : 'Save dish'}
        </button>
      </div>
    </form>
  )
}

function ImageSection({ item, mutations }: { item: MenuItem; mutations: MenuMutations }) {
  const [clientError, setClientError] = useState<string | null>(null)
  const [inputKey, setInputKey] = useState(0)
  const busy = mutations.uploadImage.isPending || mutations.removeImage.isPending
  const serverError = mutations.uploadImage.isError ? getErrorMessage(mutations.uploadImage.error) : null

  const onFile = (file: File | undefined) => {
    setClientError(null)
    if (!file) return
    // The server checks the real file contents. This check only gives faster feedback.
    if (!(ACCEPTED_IMAGE_TYPES as readonly string[]).includes(file.type)) {
      setClientError('Choose a JPEG, PNG or WebP image.')
    } else if (file.size > MAX_IMAGE_BYTES) {
      setClientError('Images must be 5 MB or smaller.')
    } else {
      mutations.uploadImage.mutate({ itemId: item.id, file })
    }
    setInputKey((key) => key + 1) // let the same file be chosen again later
  }

  return (
    <section aria-labelledby="image-heading" className="flex flex-col gap-3 border-t border-secondary/10 pt-5">
      <h3 id="image-heading" className="font-semibold">
        Photo
      </h3>
      <div className="flex flex-wrap items-center gap-4">
        {item.image_url ? (
          <img src={item.image_url} alt={`Photo of ${item.name}`} className="size-24 rounded-lg object-cover" loading="lazy" />
        ) : (
          <div className="flex size-24 items-center justify-center rounded-lg bg-background text-xs text-muted">No photo</div>
        )}
        <div className="flex flex-col gap-2">
          <input
            key={inputKey}
            type="file"
            accept={ACCEPTED_IMAGE_TYPES.join(',')}
            disabled={busy}
            onChange={(event) => onFile(event.target.files?.[0])}
            className="text-sm"
            aria-describedby="image-hint"
          />
          <p id="image-hint" className="text-xs text-muted">
            JPEG, PNG or WebP, up to 5 MB.
          </p>
          {item.image_url && (
            <button
              type="button"
              disabled={busy}
              onClick={() => mutations.removeImage.mutate(item.id)}
              className="w-fit text-sm font-semibold text-error hover:underline disabled:opacity-60"
            >
              Remove photo
            </button>
          )}
        </div>
      </div>
      {busy && <p className="text-sm text-muted">Uploading…</p>}
      {(clientError || serverError) && (
        <p role="alert" className="text-sm text-error">
          {clientError ?? serverError}
        </p>
      )}
    </section>
  )
}

function StockSection({ item, mutations }: { item: MenuItem; mutations: MenuMutations }) {
  const values = useMemo<StockFormValues>(
    () => ({
      tracked: item.inventory?.quantity != null,
      quantity: item.inventory?.quantity != null ? String(item.inventory.quantity) : '',
      low_stock_threshold: String(item.inventory?.low_stock_threshold ?? 5),
    }),
    [item],
  )
  const {
    register,
    handleSubmit,
    control,
    formState: { errors },
  } = useForm<StockFormValues>({ resolver: zodResolver(stockSchema), values })
  const tracked = useWatch({ control, name: 'tracked' })

  const save = handleSubmit(async (form) => {
    await mutations.setInventory.mutateAsync({
      itemId: item.id,
      quantity: form.tracked ? Number(form.quantity || 0) : null,
      low_stock_threshold: Number(form.low_stock_threshold || 0),
    })
  })

  return (
    <section aria-labelledby="stock-heading" className="flex flex-col gap-3 border-t border-secondary/10 pt-5">
      <h3 id="stock-heading" className="font-semibold">
        Stock
      </h3>
      <p className="text-sm text-muted">
        {item.orderable
          ? 'Customers can order this dish.'
          : item.is_available
            ? 'Sold out. Customers cannot order this dish until stock is added.'
            : 'Switched off. Customers cannot order this dish.'}
      </p>
      <form onSubmit={(event) => void save(event)} noValidate className="flex flex-col gap-3">
        <label className="flex items-center gap-3 text-sm font-semibold">
          <input type="checkbox" className="size-4 accent-primary" {...register('tracked')} />
          Track stock quantity
        </label>
        {tracked && (
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField
              label="Units on hand"
              inputMode="numeric"
              error={errors.quantity?.message}
              {...register('quantity')}
            />
            <TextField
              label="Low-stock warning at"
              inputMode="numeric"
              error={errors.low_stock_threshold?.message}
              {...register('low_stock_threshold')}
            />
          </div>
        )}
        {mutations.setInventory.isError && (
          <p role="alert" className="text-sm text-error">
            {getErrorMessage(mutations.setInventory.error)}
          </p>
        )}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={mutations.setInventory.isPending}
            className="rounded-lg border border-primary px-4 py-2 text-sm font-semibold text-primary-dark hover:bg-primary/5 disabled:opacity-60"
          >
            {mutations.setInventory.isPending ? 'Saving…' : 'Save stock'}
          </button>
        </div>
      </form>
    </section>
  )
}

function DeleteItem({ item, mutations, onDeleted }: { item: MenuItem; mutations: MenuMutations; onDeleted: () => void }) {
  const [confirming, setConfirming] = useState(false)
  return (
    <section className="flex flex-col gap-2 border-t border-secondary/10 pt-5">
      {confirming ? (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span>Delete {item.name} and its options?</span>
          <button
            type="button"
            disabled={mutations.deleteItem.isPending}
            onClick={() => mutations.deleteItem.mutate(item.id, { onSuccess: onDeleted })}
            className="rounded-lg bg-error px-3 py-1.5 font-semibold text-white disabled:opacity-60"
          >
            {mutations.deleteItem.isPending ? 'Deleting…' : 'Yes, delete'}
          </button>
          <button type="button" onClick={() => setConfirming(false)} className="font-semibold text-muted">
            Cancel
          </button>
        </div>
      ) : (
        <button type="button" onClick={() => setConfirming(true)} className="w-fit text-sm font-semibold text-error hover:underline">
          Delete dish
        </button>
      )}
      {mutations.deleteItem.isError && (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(mutations.deleteItem.error)}
        </p>
      )}
    </section>
  )
}
