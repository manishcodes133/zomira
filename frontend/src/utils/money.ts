/** Formats a decimal string from the API for display, e.g. "249.00" becomes "₹249" and "99.5" becomes "₹99.50". */
export function formatRupees(amount: string | number): string {
  const value = typeof amount === 'number' ? amount : Number(amount)
  if (Number.isNaN(value)) return '₹' + String(amount)
  return '₹' + value.toLocaleString('en-IN', { maximumFractionDigits: 2 })
}
