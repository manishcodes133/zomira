import { useMemo } from 'react'
import { useFieldArray, useForm, useWatch } from 'react-hook-form'
import {
  fromHoursFormValues,
  hoursFormError,
  toHoursFormValues,
  WEEKDAYS,
  type HoursFormValues,
} from '@/features/restaurants/schemas'
import type { OperatingHours } from '@/types/restaurant'

interface Props {
  hours: OperatingHours[]
  saving: boolean
  onSave: (days: OperatingHours[]) => Promise<unknown>
}

/** Seven-day weekly schedule. The API replaces all seven days at once, so this form always sends the full week. */
export function HoursEditor({ hours, saving, onSave }: Props) {
  // Memoised so the form only resets when the server returns new hours, not on every render.
  const initial = useMemo(() => toHoursFormValues(hours), [hours])
  const { control, register, handleSubmit, formState } = useForm<HoursFormValues>({
    values: initial,
  })
  const { fields } = useFieldArray({ control, name: 'days' })
  const days = useWatch({ control, name: 'days' })

  const onSubmit = handleSubmit(async (values) => {
    await onSave(fromHoursFormValues(values))
  })

  const hasErrors = days.some((day) => hoursFormError(day) !== null)

  return (
    <form onSubmit={(event) => void onSubmit(event)} className="flex flex-col gap-4" aria-label="Opening hours">
      <ul className="divide-y divide-secondary/10">
        {fields.map((field, index) => {
          const error = hoursFormError(days[index] ?? { is_closed: false, opens_at: '', closes_at: '' })
          const closed = days[index]?.is_closed
          return (
            <li key={field.id} className="flex flex-wrap items-center gap-3 py-3">
              <span className="w-28 font-semibold">{WEEKDAYS[index]}</span>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" className="size-4 accent-primary" {...register(`days.${index}.is_closed`)} />
                Closed
              </label>
              <label className="flex items-center gap-2 text-sm">
                <span className="sr-only">{WEEKDAYS[index]} opens at</span>
                <input
                  type="time"
                  disabled={closed}
                  aria-invalid={error ? true : undefined}
                  className="rounded-lg border border-secondary/20 px-2.5 py-1.5 disabled:bg-secondary/5 disabled:text-muted"
                  {...register(`days.${index}.opens_at`)}
                />
              </label>
              <span aria-hidden="true" className="text-muted">
                to
              </span>
              <label className="flex items-center gap-2 text-sm">
                <span className="sr-only">{WEEKDAYS[index]} closes at</span>
                <input
                  type="time"
                  disabled={closed}
                  aria-invalid={error ? true : undefined}
                  className="rounded-lg border border-secondary/20 px-2.5 py-1.5 disabled:bg-secondary/5 disabled:text-muted"
                  {...register(`days.${index}.closes_at`)}
                />
              </label>
              {error && <p className="basis-full text-sm text-error">{error}</p>}
            </li>
          )
        })}
      </ul>

      <div className="flex items-center justify-between gap-4">
        <p className="text-xs text-muted">Overnight hours (closing after midnight) are not supported yet.</p>
        <button
          type="submit"
          disabled={saving || hasErrors || formState.isSubmitting}
          className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark disabled:opacity-50"
        >
          {saving ? 'Saving…' : 'Save hours'}
        </button>
      </div>
    </form>
  )
}
