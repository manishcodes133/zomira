import { z } from 'zod'

// Mirrors the backend rules in app/modules/menus/schemas.py. Prices are kept as strings in forms.

const price = (label: string) =>
  z
    .string()
    .trim()
    .regex(/^\d{1,8}(\.\d{1,2})?$/, `Enter a ${label} in rupees, e.g. 249 or 249.50.`)
    .refine((value) => Number(value) > 0 && Number(value) <= 10000, `The ${label} must be above ₹0 and at most ₹10,000.`)

export const itemFormSchema = z.object({
  food_category_id: z.string().min(1, 'Choose a category.'),
  name: z.string().trim().min(2, 'Enter the dish name.').max(120, 'Keep the name under 120 characters.'),
  description: z.string().trim().max(500, 'Keep the description under 500 characters.'),
  food_type: z.enum(['veg', 'non_veg', 'egg']),
  base_price: price('price'),
  is_available: z.boolean(),
})

export type ItemFormValues = z.infer<typeof itemFormSchema>

export const newItemSchema = z.object({
  name: z.string().trim().min(2, 'Enter the dish name.').max(120, 'Keep the name under 120 characters.'),
  food_type: z.enum(['veg', 'non_veg', 'egg']),
  base_price: price('price'),
})

export type NewItemValues = z.infer<typeof newItemSchema>

export const categorySchema = z.object({
  name: z.string().trim().min(2, 'Enter a category name.').max(60, 'Keep the name under 60 characters.'),
})

export const variantSchema = z.object({
  name: z.string().trim().min(1, 'Enter a name, e.g. Large.').max(60, 'Keep the name under 60 characters.'),
  price_delta: z
    .string()
    .trim()
    .regex(/^\d{1,8}(\.\d{1,2})?$/, 'Enter an extra charge in rupees, or 0.')
    .refine((value) => Number(value) <= 5000, 'The extra charge must be at most ₹5,000.'),
})

export const addonSchema = z.object({
  name: z.string().trim().min(1, 'Enter a name.').max(60, 'Keep the name under 60 characters.'),
  price: z
    .string()
    .trim()
    .regex(/^\d{1,8}(\.\d{1,2})?$/, 'Enter a price in rupees, or 0.')
    .refine((value) => Number(value) <= 2000, 'The add-on price must be at most ₹2,000.'),
})

const selectionCount = (label: string, min: number) =>
  z
    .string()
    .trim()
    .regex(/^\d{1,2}$/, `Enter a whole number for ${label}.`)
    .refine((value) => Number(value) >= min && Number(value) <= 20, `${label} must be between ${min} and 20.`)

export const addonGroupSchema = z
  .object({
    name: z.string().trim().min(2, 'Enter a group name, e.g. Spice level.').max(60),
    min_select: selectionCount('minimum selections', 0),
    max_select: selectionCount('maximum selections', 1),
  })
  .refine((value) => Number(value.min_select) <= Number(value.max_select), {
    message: 'The minimum cannot exceed the maximum.',
    path: ['min_select'],
  })

export const stockSchema = z
  .object({
    tracked: z.boolean(),
    quantity: z.string().trim().regex(/^(\d{1,6})?$/, 'Enter a whole number.'),
    low_stock_threshold: z.string().trim().regex(/^\d{1,4}$/, 'Enter a whole number.'),
  })
  .refine((value) => !value.tracked || value.quantity !== '', {
    message: 'Enter how many units are on hand.',
    path: ['quantity'],
  })

export type StockFormValues = z.infer<typeof stockSchema>

/** Empty price fields mean 0. The API stores money as decimal strings. */
export function toMoney(value: string): string {
  const trimmed = value.trim()
  return trimmed === '' ? '0' : trimmed
}

export const MAX_IMAGE_BYTES = 5 * 1024 * 1024
export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const
