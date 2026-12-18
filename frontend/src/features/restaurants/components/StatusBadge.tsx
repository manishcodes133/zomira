import type { RestaurantStatus } from '@/types/restaurant'

const LABELS: Record<RestaurantStatus, { text: string; className: string }> = {
  draft: { text: 'Draft', className: 'bg-secondary/10 text-secondary' },
  pending_approval: { text: 'In review', className: 'bg-warning/20 text-secondary' },
  approved: { text: 'Approved', className: 'bg-success/15 text-success' },
  rejected: { text: 'Changes needed', className: 'bg-error/10 text-error' },
  suspended: { text: 'Suspended', className: 'bg-error/10 text-error' },
}

export function StatusBadge({ status }: { status: RestaurantStatus }) {
  const { text, className } = LABELS[status]
  return <span className={`rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide ${className}`}>{text}</span>
}
