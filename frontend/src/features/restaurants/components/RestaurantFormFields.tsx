import type { FieldErrors, UseFormRegister } from 'react-hook-form'
import { TextField } from '@/components/forms/TextField'
import type { RestaurantFormValues } from '@/features/restaurants/schemas'

interface Props {
  register: UseFormRegister<RestaurantFormValues>
  errors: FieldErrors<RestaurantFormValues>
}

const PRICE_LABELS: Record<string, string> = { '1': '₹ · under ₹200 for two', '2': '₹₹ · ₹200–500', '3': '₹₹₹ · ₹500–1000', '4': '₹₹₹₹ · above ₹1000' }

/** All editable restaurant fields. Used on registration and on the detail page. */
export function RestaurantFormFields({ register, errors }: Props) {
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <TextField label="Restaurant name" error={errors.name?.message} {...register('name')} />
      </div>
      <div className="flex flex-col gap-1.5 sm:col-span-2">
        <label htmlFor="description" className="text-sm font-semibold">
          Description
        </label>
        <textarea
          id="description"
          rows={4}
          aria-invalid={errors.description ? true : undefined}
          aria-describedby={errors.description ? 'description-error' : 'description-hint'}
          className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5 outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
          {...register('description')}
        />
        <p id="description-hint" className="text-xs text-muted">
          Required before submission: at least 20 characters about your kitchen and food.
        </p>
        {errors.description && (
          <p id="description-error" className="text-sm text-error">
            {errors.description.message}
          </p>
        )}
      </div>
      <TextField label="Contact phone" type="tel" inputMode="tel" error={errors.phone?.message} {...register('phone')} />
      <TextField label="Contact email (optional)" type="email" error={errors.email?.message} {...register('email')} />
      <div className="sm:col-span-2">
        <TextField label="Address line 1" error={errors.address_line1?.message} {...register('address_line1')} />
      </div>
      <div className="sm:col-span-2">
        <TextField label="Address line 2 (optional)" error={errors.address_line2?.message} {...register('address_line2')} />
      </div>
      <TextField label="City" error={errors.city?.message} {...register('city')} />
      <TextField label="State" error={errors.state?.message} {...register('state')} />
      <TextField label="PIN code" inputMode="numeric" error={errors.postal_code?.message} {...register('postal_code')} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="price_category" className="text-sm font-semibold">
          Price category
        </label>
        <select
          id="price_category"
          className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5 outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
          {...register('price_category')}
        >
          {Object.entries(PRICE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <TextField
        label="Average preparation time (minutes)"
        inputMode="numeric"
        error={errors.avg_prep_time_minutes?.message}
        {...register('avg_prep_time_minutes')}
      />
      <TextField
        label="Minimum order (₹)"
        inputMode="decimal"
        error={errors.min_order_amount?.message}
        {...register('min_order_amount')}
      />
      <TextField
        label="FSSAI licence number"
        inputMode="numeric"
        hint="14 digits. Required before submission."
        error={errors.fssai_license_number?.message}
        {...register('fssai_license_number')}
      />
      <TextField
        label="GSTIN (optional)"
        hint="15 characters."
        error={errors.gst_number?.message}
        {...register('gst_number')}
      />
    </div>
  )
}
