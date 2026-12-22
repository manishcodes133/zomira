import type { FoodType } from '@/types/menu'

/** Order shapes. Money is a decimal string from the API, e.g. "672.00". Statuses match the backend enums. */

export type OrderStatus =
  | 'pending_payment'
  | 'placed'
  | 'confirmed'
  | 'preparing'
  | 'ready_for_pickup'
  | 'picked_up'
  | 'out_for_delivery'
  | 'delivered'
  | 'payment_failed'
  | 'cancelled'
  | 'rejected'
  | 'refund_pending'
  | 'refunded'

export type PaymentMethod = 'razorpay' | 'cod'

export interface OrderSummary {
  id: string
  order_number: string
  status: OrderStatus
  payment_method: PaymentMethod
  payment_status: string
  restaurant_id: string
  restaurant_name: string
  item_count: number
  total: string
  currency: string
  created_at: string
}

export interface OrderItem {
  id: string
  name: string
  food_type: FoodType
  variant_name: string | null
  addons: { name: string; price: string }[]
  unit_price: string
  quantity: number
  line_total: string
}

export interface OrderDetail extends OrderSummary {
  items: OrderItem[]
  address: {
    recipient_name: string
    phone: string
    line1: string
    line2: string | null
    landmark: string | null
    city: string
    state: string
    postal_code: string
  }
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
  coupon_code: string | null
  cancellation_reason: string | null
  prep_delay_minutes: number
  placed_at: string | null
  pending_expires_at: string | null
  can_cancel: boolean
  can_retry_payment: boolean
  history: { from_status: string | null; to_status: OrderStatus; note: string | null; created_at: string }[]
  payments: { provider: string; status: string; failure_reason: string | null; created_at: string }[]
  refunds: { amount: string; status: string; reason: string; created_at: string }[]
}

/** What the browser needs to open Razorpay Checkout. Contains the public key id only. */
export interface Checkout {
  order_id: string
  order_number: string
  key_id: string
  provider_order_id: string
  amount_paise: number
  currency: string
  description: string
}

export interface PlaceOrderResult {
  order: OrderDetail
  checkout: Checkout | null
}

export interface PlaceOrderInput {
  address_id: string
  coupon_code?: string
  payment_method: PaymentMethod
  client_request_id: string
}

export interface VerifyPaymentInput {
  razorpay_order_id: string
  razorpay_payment_id: string
  razorpay_signature: string
}

/** Restaurant dashboard figures. Dates are restaurant days (India time), as YYYY-MM-DD. */
export interface RestaurantSummary {
  days: number
  from_date: string
  to_date: string
  orders: number
  open_orders: number
  revenue: string
  average_acceptance_minutes: string | null
  by_status: Record<string, number>
  top_items: { name: string; quantity: number; revenue: string }[]
  daily: { date: string; orders: number; revenue: string }[]
}

export type RestaurantOrderTarget = 'confirmed' | 'preparing' | 'ready_for_pickup' | 'rejected'
