import type { Menu } from '@/types/menu'
import type { Page } from '@/types/restaurant'

/** Public discovery shapes. Money is a decimal string, times are HH:MM in the restaurant's local time (India). */

export interface Chip {
  id: string
  name: string
  slug: string
}

export interface CategoryTile extends Chip {
  restaurant_count: number
}

export interface RestaurantCard {
  id: string
  slug: string
  name: string
  city: string
  price_category: number
  avg_prep_time_minutes: number
  min_order_amount: string
  cuisines: Chip[]
  is_accepting_orders: boolean
  /** Accepting orders AND inside opening hours right now (Asia/Kolkata). */
  is_open_now: boolean
  /** null for visitors; true or false for signed-in customers. */
  is_favourite: boolean | null
}

export interface OperatingHours {
  day_of_week: number
  is_closed: boolean
  opens_at: string | null
  closes_at: string | null
}

export interface RestaurantDetail extends RestaurantCard {
  description: string | null
  phone: string
  address_line1: string
  address_line2: string | null
  state: string
  postal_code: string
  categories: Chip[]
  operating_hours: OperatingHours[]
  menu: Menu
}

export interface Home {
  categories: CategoryTile[]
  cuisines: CategoryTile[]
  open_now: RestaurantCard[]
  newly_added: RestaurantCard[]
}

export type SortKey = 'name' | 'prep_time' | 'price_low' | 'price_high'

/** Filters as the listing page holds them. Arrays are slugs, prices are category numbers 1 to 4. */
export interface DiscoveryFilters {
  q: string
  cuisine: string[]
  category: string[]
  price: number[]
  has_veg: boolean
  open_now: boolean
  sort: SortKey
}

export type RestaurantPage = Page<RestaurantCard>
