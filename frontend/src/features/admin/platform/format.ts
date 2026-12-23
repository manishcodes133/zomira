/** Formats a decimal string from the API as rupees. */
export function formatRupees(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const amount = Number(value)
  if (Number.isNaN(amount)) return String(value)
  return `₹${amount.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function formatDateTime(value: string | null | undefined): string {
  return value ? new Date(value).toLocaleString('en-IN') : '—'
}

/** Turns snake_case codes such as out_for_delivery into words. */
export function humanize(code: string): string {
  return code.replace(/_/g, ' ')
}

/** Reads a reason typed by an admin. The API needs at least 3 characters. */
export const MIN_REASON_LENGTH = 3
