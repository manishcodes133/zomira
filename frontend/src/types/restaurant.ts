export type RestaurantStatus = 'draft' | 'pending_approval' | 'approved' | 'rejected' | 'suspended'

export type MyRole = 'owner' | 'manager' | 'staff' | 'admin'

export interface CatalogRef {
  id: string
  name: string
  slug: string
}

export interface CatalogItem extends CatalogRef {
  is_active: boolean
}

/** Times are HH:MM (24-hour, local to the restaurant). Null for closed days. */
export interface OperatingHours {
  day_of_week: number
  is_closed: boolean
  opens_at: string | null
  closes_at: string | null
}

export interface Restaurant {
  id: string
  slug: string
  name: string
  description: string | null
  phone: string
  email: string | null
  address_line1: string
  address_line2: string | null
  city: string
  state: string
  postal_code: string
  latitude: number | null
  longitude: number | null
  fssai_license_number: string | null
  gst_number: string | null
  price_category: number
  avg_prep_time_minutes: number
  /** Decimal string from the API, e.g. "150.00". */
  min_order_amount: string
  currency: string
  status: RestaurantStatus
  is_accepting_orders: boolean
  rejection_reason: string | null
  submitted_at: string | null
  reviewed_at: string | null
  categories: CatalogRef[]
  cuisines: CatalogRef[]
  operating_hours: OperatingHours[]
  my_role: MyRole
}

/** Body accepted by POST and PATCH /api/restaurants. */
export interface RestaurantInput {
  name: string
  description: string | null
  phone: string
  email: string | null
  address_line1: string
  address_line2: string | null
  city: string
  state: string
  postal_code: string
  fssai_license_number: string | null
  gst_number: string | null
  price_category: number
  avg_prep_time_minutes: number
  min_order_amount: string
}

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}
