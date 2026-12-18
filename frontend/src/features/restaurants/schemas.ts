import { z } from 'zod'
import type { OperatingHours, Restaurant, RestaurantInput } from '@/types/restaurant'

// Mirrors backend rules in app/modules/restaurants/schemas.py. Numbers are kept as strings in the form
// and converted in toRestaurantInput, so the input and output types stay identical for the resolver.

const optionalText = (max: number, message: string) =>
  z.string().trim().max(max, message).optional().or(z.literal(''))

export const restaurantFormSchema = z.object({
  name: z.string().trim().min(2, 'Enter the restaurant name.').max(120, 'Keep the name under 120 characters.'),
  description: optionalText(1000, 'Keep the description under 1000 characters.'),
  phone: z
    .string()
    .trim()
    .regex(/^\+?[0-9]{10,15}$/, 'Enter a valid phone number, digits only.'),
  email: z.string().trim().email('Enter a valid email address.').or(z.literal('')),
  address_line1: z.string().trim().min(5, 'Enter the street address.').max(200),
  address_line2: optionalText(200, 'Keep this under 200 characters.'),
  city: z.string().trim().min(2, 'Enter the city.').max(100),
  state: z.string().trim().min(2, 'Enter the state.').max(100),
  postal_code: z.string().trim().regex(/^[1-9][0-9]{5}$/, 'Enter a 6-digit PIN code.'),
  price_category: z.enum(['1', '2', '3', '4']),
  avg_prep_time_minutes: z
    .string()
    .trim()
    .regex(/^\d+$/, 'Enter whole minutes.')
    .refine((value) => Number(value) >= 5 && Number(value) <= 180, 'Between 5 and 180 minutes.'),
  min_order_amount: z
    .string()
    .trim()
    .regex(/^\d{1,8}(\.\d{1,2})?$/, 'Enter an amount in rupees, e.g. 150 or 150.50.')
    .refine((value) => Number(value) <= 10000, 'Keep the minimum order under ₹10,000.'),
  fssai_license_number: z.string().trim().regex(/^(\d{14})?$/, 'FSSAI licence numbers have 14 digits.'),
  gst_number: z
    .string()
    .trim()
    .regex(/^([0-9A-Z]{15})?$/, 'GSTIN has 15 characters, uppercase letters and digits.'),
})

export type RestaurantFormValues = z.infer<typeof restaurantFormSchema>

const emptyToNull = (value: string | undefined) => (value && value.trim() !== '' ? value.trim() : null)

/** Server copy to form values. Inverse of toRestaurantInput. */
export function toRestaurantFormValues(restaurant: Restaurant): RestaurantFormValues {
  return {
    name: restaurant.name,
    description: restaurant.description ?? '',
    phone: restaurant.phone,
    email: restaurant.email ?? '',
    address_line1: restaurant.address_line1,
    address_line2: restaurant.address_line2 ?? '',
    city: restaurant.city,
    state: restaurant.state,
    postal_code: restaurant.postal_code,
    price_category: String(restaurant.price_category) as RestaurantFormValues['price_category'],
    avg_prep_time_minutes: String(restaurant.avg_prep_time_minutes),
    min_order_amount: restaurant.min_order_amount,
    fssai_license_number: restaurant.fssai_license_number ?? '',
    gst_number: restaurant.gst_number ?? '',
  }
}

export function toRestaurantInput(values: RestaurantFormValues): RestaurantInput {
  return {
    name: values.name,
    description: emptyToNull(values.description),
    phone: values.phone,
    email: emptyToNull(values.email),
    address_line1: values.address_line1,
    address_line2: emptyToNull(values.address_line2),
    city: values.city,
    state: values.state,
    postal_code: values.postal_code,
    fssai_license_number: emptyToNull(values.fssai_license_number),
    gst_number: emptyToNull(values.gst_number),
    price_category: Number(values.price_category),
    avg_prep_time_minutes: Number(values.avg_prep_time_minutes),
    min_order_amount: values.min_order_amount,
  }
}

export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'] as const

export interface HoursFormDay {
  is_closed: boolean
  opens_at: string
  closes_at: string
}

export interface HoursFormValues {
  days: HoursFormDay[]
}

/** Client-side check of one day's window. HH:MM strings compare correctly as text. */
export function hoursFormError(day: HoursFormDay): string | null {
  if (day.is_closed) return null
  if (!day.opens_at || !day.closes_at) return 'Set both opening and closing times, or mark the day closed.'
  if (day.closes_at <= day.opens_at) return 'Closing time must be after opening time.'
  return null
}

export function toHoursFormValues(hours: OperatingHours[]): HoursFormValues {
  const byDay = new Map(hours.map((h) => [h.day_of_week, h]))
  return {
    days: WEEKDAYS.map((_, index) => {
      const existing = byDay.get(index)
      return {
        is_closed: existing?.is_closed ?? false,
        opens_at: trimSeconds(existing?.opens_at) ?? '10:00',
        closes_at: trimSeconds(existing?.closes_at) ?? '22:00',
      }
    }),
  }
}

export function fromHoursFormValues(values: HoursFormValues): OperatingHours[] {
  return values.days.map((day, index) => ({
    day_of_week: index,
    is_closed: day.is_closed,
    opens_at: day.is_closed ? null : day.opens_at,
    closes_at: day.is_closed ? null : day.closes_at,
  }))
}

/** API returns HH:MM:SS; the time input uses HH:MM. */
function trimSeconds(value: string | null | undefined): string | undefined {
  return value ? value.slice(0, 5) : undefined
}
