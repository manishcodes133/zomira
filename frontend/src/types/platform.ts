/** Platform administration types. Money arrives as decimal strings; the server decides what each user may see. */

export interface DayPoint {
  date: string
  orders: number
  revenue: string
  commission: string
}

export interface TopRestaurant {
  restaurant_id: string
  name: string
  orders: number
  revenue: string
  commission: string
}

export interface Dashboard {
  days: number
  customers: number
  approved_restaurants: number
  pending_restaurant_reviews: number
  approved_delivery_partners: number
  pending_delivery_applications: number
  orders: number
  revenue: string
  commission: string
  open_orders: number
  open_deliveries: number
  failed_payments: number
  pending_refunds: number
  daily: DayPoint[]
  top_restaurants: TopRestaurant[]
}

export interface AdminUser {
  id: string
  email: string
  full_name: string
  phone: string | null
  is_active: boolean
  roles: string[]
  created_at: string
}

export interface Coupon {
  id: string
  code: string
  description: string | null
  discount_type: 'percent' | 'flat'
  value: string
  max_discount: string | null
  min_order_amount: string
  restaurant_id: string | null
  starts_at: string | null
  ends_at: string | null
  is_active: boolean
  usage_limit: number | null
  redemption_count: number
}

export interface CouponInput {
  code: string
  description?: string
  discount_type: 'percent' | 'flat'
  value: string
  min_order_amount?: string
  usage_limit?: number
}

export interface CommissionRow {
  restaurant_id: string
  name: string
  status: string
  percent: string | null
  effective_percent: string
}

export interface MonitorOrder {
  id: string
  order_number: string
  status: string
  payment_method: string
  payment_status: string
  restaurant_id: string
  restaurant_name: string
  total: string
  created_at: string
}

export interface MonitorPayment {
  id: string
  order_number: string
  provider: string
  provider_order_id: string | null
  provider_payment_id: string | null
  amount: string
  status: string
  failure_reason: string | null
  created_at: string
}

export interface MonitorRefund {
  id: string
  order_number: string
  provider_refund_id: string | null
  amount: string
  status: string
  reason: string | null
  failure_reason: string | null
  created_at: string
}

export interface AuditEntry {
  id: string
  actor_email: string | null
  action: string
  entity_type: string
  entity_id: string
  details: Record<string, unknown> | null
  created_at: string
}

export interface DeliveryPartnerReview {
  id: string
  status: 'pending_review' | 'approved' | 'rejected' | 'suspended'
  availability: string
  vehicle_type: string
  vehicle_number: string | null
  city: string
  review_note: string | null
  full_name: string
  email: string
  phone: string | null
  reviewed_at: string | null
  created_at: string
}
