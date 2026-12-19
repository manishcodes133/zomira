import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { TextField } from '@/components/forms/TextField'
import {
  addressSchema,
  emptyAddressValues,
  toAddressInput,
  toAddressValues,
  type AddressFormValues,
} from '@/features/addresses/schemas'
import type { Address, AddressInput } from '@/types/commerce'

interface Props {
  initial?: Address
  submitLabel: string
  pending: boolean
  onSubmit: (input: AddressInput) => Promise<void>
  onCancel: () => void
}

export function AddressForm({ initial, submitLabel, pending, onSubmit, onCancel }: Props) {
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<AddressFormValues>({
    resolver: zodResolver(addressSchema),
    defaultValues: initial ? toAddressValues(initial) : emptyAddressValues,
  })

  const submit = handleSubmit(async (values) => {
    await onSubmit(toAddressInput(values))
  })

  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="grid gap-4 sm:grid-cols-2">
      <TextField label="Label" placeholder="Home, Office…" error={errors.label?.message} {...register('label')} />
      <TextField label="Recipient name" autoComplete="name" error={errors.recipient_name?.message} {...register('recipient_name')} />
      <TextField label="Mobile number" type="tel" autoComplete="tel" error={errors.phone?.message} {...register('phone')} />
      <TextField label="PIN code" inputMode="numeric" autoComplete="postal-code" error={errors.postal_code?.message} {...register('postal_code')} />
      <div className="sm:col-span-2">
        <TextField
          label="House, flat or building"
          autoComplete="address-line1"
          error={errors.line1?.message}
          {...register('line1')}
        />
      </div>
      <div className="sm:col-span-2">
        <TextField label="Street or area (optional)" autoComplete="address-line2" error={errors.line2?.message} {...register('line2')} />
      </div>
      <TextField label="Landmark (optional)" error={errors.landmark?.message} {...register('landmark')} />
      <TextField label="City" autoComplete="address-level2" error={errors.city?.message} {...register('city')} />
      <TextField label="State" autoComplete="address-level1" error={errors.state?.message} {...register('state')} />
      <label className="flex items-center gap-2 text-sm font-semibold sm:col-span-2">
        <input type="checkbox" {...register('is_default')} />
        Use as my default address
      </label>

      <div className="flex justify-end gap-2 sm:col-span-2">
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-secondary/20 px-4 py-2.5 text-sm font-semibold hover:bg-background"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={isSubmitting || pending}
          className="rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
        >
          {pending ? 'Saving…' : submitLabel}
        </button>
      </div>
    </form>
  )
}
