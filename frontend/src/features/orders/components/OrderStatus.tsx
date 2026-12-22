import type { OrderStatus } from '@/types/orders'
import { statusLabel } from '@/features/orders/status'

const TONE: Record<OrderStatus, string> = {
  pending_payment: 'bg-warning/15 text-warning',
  placed: 'bg-primary/10 text-primary-dark',
  confirmed: 'bg-primary/10 text-primary-dark',
  preparing: 'bg-primary/10 text-primary-dark',
  ready_for_pickup: 'bg-primary/10 text-primary-dark',
  picked_up: 'bg-primary/10 text-primary-dark',
  out_for_delivery: 'bg-primary/10 text-primary-dark',
  delivered: 'bg-success/15 text-success',
  payment_failed: 'bg-error/10 text-error',
  cancelled: 'bg-secondary/10 text-muted',
  rejected: 'bg-error/10 text-error',
  refund_pending: 'bg-warning/15 text-warning',
  refunded: 'bg-secondary/10 text-muted',
}

export function OrderStatusBadge({ status }: { status: OrderStatus }) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${TONE[status]}`}>{statusLabel(status)}</span>
  )
}
