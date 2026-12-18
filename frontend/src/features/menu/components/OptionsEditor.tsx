import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { TextField } from '@/components/forms/TextField'
import { addonGroupSchema, addonSchema, toMoney, variantSchema } from '@/features/menu/schemas'
import type { MenuMutations } from '@/features/menu/useMenu'
import { getErrorMessage } from '@/services/apiClient'
import type { MenuItem } from '@/types/menu'

interface Props {
  item: MenuItem
  mutations: MenuMutations
}

/** Variants (size or portion) and add-on groups for one item. Each change saves immediately. */
export function OptionsEditor({ item, mutations }: Props) {
  const options = mutations.options
  return (
    <div className="flex flex-col gap-8 border-t border-secondary/10 pt-5">
      <section aria-labelledby="variants-heading" className="flex flex-col gap-3">
        <h3 id="variants-heading" className="font-semibold">
          Variants
        </h3>
        <p className="text-sm text-muted">Sizes or portions. The extra charge is added to the base price.</p>
        {item.variants.length === 0 && <p className="text-sm text-muted">No variants yet.</p>}
        <ul className="divide-y divide-secondary/10">
          {item.variants.map((variant) => (
            <li key={variant.id} className="flex flex-wrap items-center justify-between gap-3 py-2 text-sm">
              <span className="font-medium">{variant.name}</span>
              <span className="text-muted">+ ₹{variant.price_delta}</span>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  className="size-4 accent-primary"
                  checked={variant.is_available}
                  onChange={(event) =>
                    options.updateVariant.mutate({
                      itemId: item.id,
                      variantId: variant.id,
                      is_available: event.target.checked,
                    })
                  }
                />
                Available
              </label>
              <button
                type="button"
                onClick={() => options.deleteVariant.mutate({ itemId: item.id, variantId: variant.id })}
                className="text-sm font-semibold text-error hover:underline"
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
        <AddVariantForm itemId={item.id} mutations={mutations} />
        <OptionError error={options.updateVariant.error ?? options.deleteVariant.error} />
      </section>

      <section aria-labelledby="addons-heading" className="flex flex-col gap-4">
        <h3 id="addons-heading" className="font-semibold">
          Add-on groups
        </h3>
        <p className="text-sm text-muted">
          Set a minimum of 1 to make a group required. Customers choose between the minimum and maximum.
        </p>
        {item.addon_groups.map((group) => (
          <div key={group.id} className="flex flex-col gap-3 rounded-lg border border-secondary/10 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-semibold">{group.name}</p>
                <p className="text-xs text-muted">
                  Choose {group.min_select} to {group.max_select}
                </p>
              </div>
              <button
                type="button"
                onClick={() => options.deleteAddonGroup.mutate({ itemId: item.id, groupId: group.id })}
                className="text-sm font-semibold text-error hover:underline"
              >
                Delete group
              </button>
            </div>
            <ul className="divide-y divide-secondary/10">
              {group.addons.map((addon) => (
                <li key={addon.id} className="flex flex-wrap items-center justify-between gap-3 py-2 text-sm">
                  <span>{addon.name}</span>
                  <span className="text-muted">+ ₹{addon.price}</span>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      className="size-4 accent-primary"
                      checked={addon.is_available}
                      onChange={(event) =>
                        options.updateAddon.mutate({
                          itemId: item.id,
                          groupId: group.id,
                          addonId: addon.id,
                          is_available: event.target.checked,
                        })
                      }
                    />
                    Available
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      options.deleteAddon.mutate({ itemId: item.id, groupId: group.id, addonId: addon.id })
                    }
                    className="text-sm font-semibold text-error hover:underline"
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
            <AddAddonForm itemId={item.id} groupId={group.id} mutations={mutations} />
          </div>
        ))}
        <AddAddonGroupForm itemId={item.id} mutations={mutations} />
        <OptionError
          error={
            options.createAddonGroup.error ?? options.deleteAddonGroup.error ?? options.createAddon.error ??
            options.updateAddon.error ?? options.deleteAddon.error
          }
        />
      </section>
    </div>
  )
}

function OptionError({ error }: { error: unknown }) {
  if (!error) return null
  return (
    <p role="alert" className="text-sm text-error">
      {getErrorMessage(error)}
    </p>
  )
}

function AddVariantForm({ itemId, mutations }: { itemId: string; mutations: MenuMutations }) {
  const { register, handleSubmit, reset, formState: { errors } } = useForm({
    resolver: zodResolver(variantSchema),
    defaultValues: { name: '', price_delta: '0' },
  })
  const submit = handleSubmit(async (values) => {
    await mutations.options.createVariant.mutateAsync({
      itemId,
      name: values.name,
      price_delta: toMoney(values.price_delta),
    })
    reset({ name: '', price_delta: '0' })
  })
  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
      <TextField label="Variant name" placeholder="Large" error={errors.name?.message} {...register('name')} />
      <TextField label="Extra charge (₹)" inputMode="decimal" error={errors.price_delta?.message} {...register('price_delta')} />
      <button
        type="submit"
        disabled={mutations.options.createVariant.isPending}
        className="rounded-lg border border-primary px-4 py-2.5 text-sm font-semibold text-primary-dark hover:bg-primary/5 disabled:opacity-60"
      >
        Add variant
      </button>
    </form>
  )
}

function AddAddonForm({ itemId, groupId, mutations }: { itemId: string; groupId: string; mutations: MenuMutations }) {
  const { register, handleSubmit, reset, formState: { errors } } = useForm({
    resolver: zodResolver(addonSchema),
    defaultValues: { name: '', price: '0' },
  })
  const submit = handleSubmit(async (values) => {
    await mutations.options.createAddon.mutateAsync({
      itemId,
      groupId,
      name: values.name,
      price: toMoney(values.price),
    })
    reset({ name: '', price: '0' })
  })
  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
      <TextField label="Add-on name" placeholder="Extra cheese" error={errors.name?.message} {...register('name')} />
      <TextField label="Price (₹)" inputMode="decimal" error={errors.price?.message} {...register('price')} />
      <button
        type="submit"
        disabled={mutations.options.createAddon.isPending}
        className="rounded-lg border border-primary px-4 py-2.5 text-sm font-semibold text-primary-dark hover:bg-primary/5 disabled:opacity-60"
      >
        Add to group
      </button>
    </form>
  )
}

function AddAddonGroupForm({ itemId, mutations }: { itemId: string; mutations: MenuMutations }) {
  const { register, handleSubmit, reset, formState: { errors } } = useForm({
    resolver: zodResolver(addonGroupSchema),
    defaultValues: { name: '', min_select: '0', max_select: '1' },
  })
  const submit = handleSubmit(async (values) => {
    await mutations.options.createAddonGroup.mutateAsync({
      itemId,
      name: values.name,
      min_select: Number(values.min_select),
      max_select: Number(values.max_select),
    })
    reset({ name: '', min_select: '0', max_select: '1' })
  })
  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="grid gap-3 rounded-lg bg-background p-4 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <TextField label="New group name" placeholder="Spice level" error={errors.name?.message} {...register('name')} />
      </div>
      <TextField label="Minimum to choose" inputMode="numeric" error={errors.min_select?.message} {...register('min_select')} />
      <TextField label="Maximum to choose" inputMode="numeric" error={errors.max_select?.message} {...register('max_select')} />
      <div className="flex justify-end sm:col-span-2">
        <button
          type="submit"
          disabled={mutations.options.createAddonGroup.isPending}
          className="rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
        >
          Add group
        </button>
      </div>
    </form>
  )
}
