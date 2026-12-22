/** Delivery partner shapes. Money is a decimal string from the API. Statuses match the backend enums. */

export type PartnerStatus = 'pending_review' | 'approved' | 'rejected' | 'suspended'
export type Availability = 'offline' | 'online'
export type VehicleType = 'bicycle' | 'scooter' | 'motorcycle' | 'car'

export type DeliveryStatus =
  | 'searching'
  | 'offered'
  | 'assigned'
  | 'picked_up'
  | 'out_for_delivery'
  | 'delivered'
  | 'assignment_failed'

export interface Partner {
  id: string
  status: PartnerStatus
  availability: Availability
  vehicle_type: VehicleType
  vehicle_number: string | null
  city: string
  review_note: string | null
  last_location_at: string | null
  created_at: string
}

export interface DeliveryOffer {
  id: string
  delivery_id: string
  restaurant_name: string
  restaurant_city: string
  distance_km: string | null
  cod_amount: string | null
  offered_at: string
  expires_at: string
}

export interface DeliveryAddress {
  name: string
  line1: string
  line2: string | null
  landmark: string | null
  city: string
  postal_code: string
}

export interface StatusEvent {
  from_status: string | null
  to_status: string
  actor: string
  note: string | null
  created_at: string
}

export interface Delivery {
  id: string
  order_id: string
  order_number: string
  status: DeliveryStatus
  restaurant_name: string
  restaurant_address: DeliveryAddress
  /** Present only while the partner is carrying the order. */
  customer: DeliveryAddress | null
  customer_phone: string | null
  total: string
  payment_method: 'razorpay' | 'cod'
  cod_amount: string | null
  cod_collected_at: string | null
  ready_at: string
  assigned_at: string | null
  picked_up_at: string | null
  delivered_at: string | null
  history: StatusEvent[]
}

export interface DeliveryStats {
  delivered_total: number
  delivered_today: number
  cod_collected_total: string
  open_deliveries: number
  pending_offers: number
}

export interface PartnerApplicationInput {
  vehicle_type: VehicleType
  vehicle_number?: string
  city: string
}
