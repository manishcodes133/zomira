import type { FoodType } from '@/types/menu'

/** Cart, address and checkout shapes. Money is a decimal string from the API, e.g. "320.00". */

export interface Issue {
  code: string
  message: string
}

export interface CartVariant {
  id: string
  name: string
  price_delta: string
}

export interface CartAddon {
  id: string
  name: string
  price: string
}

export interface CartLine {
  id: string
  menu_item_id: string
  name: string
  food_type: FoodType
  variant: CartVariant | null
  addons: CartAddon[]
  quantity: number
  unit_price: string
  line_total: string
  issues: Issue[]
}

export interface CartRestaurant {
  id: string
  slug: string
  name: string
  is_accepting_orders: boolean
  is_open_now: boolean
  min_order_amount: string
}

export interface Cart {
  restaurant: CartRestaurant | null
  lines: CartLine[]
  item_count: number
  subtotal: string
  /** Restaurant-level problems: closed, suspended, or below the minimum order. */
  issues: Issue[]
  can_checkout: boolean
}

export interface CartItemInput {
  menu_item_id: string
  variant_id: string | null
  addon_ids: string[]
  quantity: number
}

export interface Address {
  id: string
  label: string | null
  recipient_name: string
  phone: string
  line1: string
  line2: string | null
  landmark: string | null
  city: string
  state: string
  postal_code: string
  is_default: boolean
}

export type AddressInput = Omit<Address, 'id'>

export interface QuoteInput {
  address_id: string
  coupon_code?: string
}

export interface Quote {
  restaurant: CartRestaurant
  lines: CartLine[]
  address: Address
  coupon: { code: string; description: string | null; discount_type: string; value: string } | null
  totals: {
    subtotal: string
    discount: string
    taxable_amount: string
    tax_percent: string
    tax: string
    delivery_fee: string
    total: string
    currency: string
  }
  issues: Issue[]
  can_place_order: boolean
}
