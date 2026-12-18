/** The standard Indian veg / non-veg marker: a square with a dot. Shown beside every dish. */
export function FoodTypeMarker({ foodType }: { foodType: 'veg' | 'non_veg' | 'egg' }) {
  const color = foodType === 'veg' ? 'border-success text-success' : foodType === 'egg' ? 'border-warning text-warning' : 'border-error text-error'
  const label = foodType === 'veg' ? 'Vegetarian' : foodType === 'egg' ? 'Contains egg' : 'Non-vegetarian'
  return (
    <span
      role="img"
      aria-label={label}
      title={label}
      className={`inline-flex size-4 shrink-0 items-center justify-center rounded-sm border-2 ${color}`}
    >
      <span className="size-1.5 rounded-full bg-current" />
    </span>
  )
}
