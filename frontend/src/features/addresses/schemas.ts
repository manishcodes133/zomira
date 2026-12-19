import { z } from 'zod'
import type { Address, AddressInput } from '@/types/commerce'

const optionalText = (max: number, message: string) => z.string().trim().max(max, message)

export const addressSchema = z.object({
  label: optionalText(30, 'Keep the label to 30 characters or fewer.'),
  recipient_name: z.string().trim().min(2, 'Enter the recipient name.').max(120, 'Keep the name to 120 characters or fewer.'),
  phone: z
    .string()
    .trim()
    .regex(/^\+?[0-9]{10,15}$/, 'Enter a valid mobile number, digits only.'),
  line1: z.string().trim().min(5, 'Enter the house, flat or building.').max(200, 'Keep it to 200 characters or fewer.'),
  line2: optionalText(200, 'Keep it to 200 characters or fewer.'),
  landmark: optionalText(120, 'Keep it to 120 characters or fewer.'),
  city: z.string().trim().min(2, 'Enter the city.').max(80, 'Keep it to 80 characters or fewer.'),
  state: z.string().trim().min(2, 'Enter the state.').max(80, 'Keep it to 80 characters or fewer.'),
  postal_code: z.string().trim().regex(/^[0-9]{6}$/, 'Enter a 6-digit PIN code.'),
  is_default: z.boolean(),
})

export type AddressFormValues = z.infer<typeof addressSchema>

export const emptyAddressValues: AddressFormValues = {
  label: '',
  recipient_name: '',
  phone: '',
  line1: '',
  line2: '',
  landmark: '',
  city: '',
  state: '',
  postal_code: '',
  is_default: false,
}

export function toAddressValues(address: Address): AddressFormValues {
  return {
    label: address.label ?? '',
    recipient_name: address.recipient_name,
    phone: address.phone,
    line1: address.line1,
    line2: address.line2 ?? '',
    landmark: address.landmark ?? '',
    city: address.city,
    state: address.state,
    postal_code: address.postal_code,
    is_default: address.is_default,
  }
}

/** Empty optional fields are sent as null so the server stores "no value", not an empty string. */
export function toAddressInput(values: AddressFormValues): AddressInput {
  return {
    label: values.label || null,
    recipient_name: values.recipient_name,
    phone: values.phone,
    line1: values.line1,
    line2: values.line2 || null,
    landmark: values.landmark || null,
    city: values.city,
    state: values.state,
    postal_code: values.postal_code,
    is_default: values.is_default,
  }
}
