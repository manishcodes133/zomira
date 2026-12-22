import type { OrderStatus } from '@/types/orders'

export const LABELS: Record<OrderStatus, string> = {
  pending_payment: 'Awaiting payment',
  placed: 'Placed',
  confirmed: 'Accepted by restaurant',
  preparing: 'Being prepared',
  ready_for_pickup: 'Ready for pickup',
  picked_up: 'Picked up',
  out_for_delivery: 'Out for delivery',
  delivered: 'Delivered',
  payment_failed: 'Payment not completed',
  cancelled: 'Cancelled',
  rejected: 'Rejected by restaurant',
  refund_pending: 'Refund in progress',
  refunded: 'Refunded',
}

export function statusLabel(status: OrderStatus): string {
  return LABELS[status]
}

/** The delivery path a placed order walks through. Closed or refunded orders are not shown as a path. */
export const PROGRESS: OrderStatus[] = ['placed', 'confirmed', 'preparing', 'ready_for_pickup', 'picked_up', 'out_for_delivery', 'delivered']
