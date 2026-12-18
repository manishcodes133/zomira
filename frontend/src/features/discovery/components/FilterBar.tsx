import { useEffect, useState } from 'react'
import { PRICE_LABELS, SORT_OPTIONS, toggleValue } from '@/features/discovery/filters'
import type { CatalogItem } from '@/types/restaurant'
import type { DiscoveryFilters, SortKey } from '@/types/discovery'

const SEARCH_DEBOUNCE_MS = 300

/** Updates are functions of the latest filters, so a late debounced search cannot undo a filter changed meanwhile. */
export type FilterUpdate = (current: DiscoveryFilters) => DiscoveryFilters

interface Props {
  filters: DiscoveryFilters
  cuisines: CatalogItem[]
  categories: CatalogItem[]
  onChange: (update: FilterUpdate) => void
}

export function FilterBar({ filters, cuisines, categories, onChange }: Props) {
  return (
    <div className="flex flex-col gap-4">
      <SearchInput value={filters.q} onDebouncedChange={(q) => onChange((current) => ({ ...current, q }))} />

      <div className="flex flex-wrap items-center gap-2">
        <Toggle label="Open now" active={filters.open_now} onClick={() => onChange((current) => ({ ...current, open_now: !current.open_now }))} />
        <Toggle label="Has veg" active={filters.has_veg} onClick={() => onChange((current) => ({ ...current, has_veg: !current.has_veg }))} />
        {([1, 2, 3, 4] as const).map((price) => (
          <Toggle
            key={price}
            label={PRICE_LABELS[price]}
            active={filters.price.includes(price)}
            onClick={() => onChange((current) => ({ ...current, price: toggleValue(current.price, price) }))}
          />
        ))}
        <label className="ml-auto flex items-center gap-2 text-sm font-semibold text-secondary">
          Sort
          <select
            value={filters.sort}
            onChange={(event) => onChange((current) => ({ ...current, sort: event.target.value as SortKey }))}
            className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 text-sm"
          >
            {SORT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ChipGroup
        legend="Cuisine"
        items={cuisines}
        selected={filters.cuisine}
        onToggle={(slug) => onChange((current) => ({ ...current, cuisine: toggleValue(current.cuisine, slug) }))}
      />
      <ChipGroup
        legend="Category"
        items={categories}
        selected={filters.category}
        onToggle={(slug) => onChange((current) => ({ ...current, category: toggleValue(current.category, slug) }))}
      />
    </div>
  )
}

/** Keeps the typed text local and only reports it after the user pauses, so each keystroke is not a request. */
function SearchInput({ value, onDebouncedChange }: { value: string; onDebouncedChange: (q: string) => void }) {
  const [text, setText] = useState(value)

  useEffect(() => {
    if (text === value) return
    const timer = window.setTimeout(() => onDebouncedChange(text), SEARCH_DEBOUNCE_MS)
    return () => window.clearTimeout(timer)
    // Only the typed text drives this effect. The parent applies the latest filters when it fires.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text])

  return (
    <label className="flex flex-col gap-1.5">
      <span className="sr-only">Search restaurants, dishes or cuisines</span>
      <input
        type="search"
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder="Search restaurants, dishes or cuisines"
        maxLength={100}
        className="w-full rounded-lg border border-secondary/20 bg-surface px-4 py-3 text-base focus:border-primary focus:outline-2 focus:outline-primary/40"
      />
    </label>
  )
}

function Toggle({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={
        active
          ? 'rounded-full bg-secondary px-3.5 py-1.5 text-sm font-semibold text-white'
          : 'rounded-full border border-secondary/20 bg-surface px-3.5 py-1.5 text-sm font-semibold text-secondary hover:bg-background'
      }
    >
      {label}
    </button>
  )
}

function ChipGroup({
  legend,
  items,
  selected,
  onToggle,
}: {
  legend: string
  items: CatalogItem[]
  selected: string[]
  onToggle: (slug: string) => void
}) {
  const active = items.filter((item) => item.is_active)
  if (active.length === 0) return null
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="text-sm font-semibold text-muted">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {active.map((item) => (
          <Toggle
            key={item.slug}
            label={item.name}
            active={selected.includes(item.slug)}
            onClick={() => onToggle(item.slug)}
          />
        ))}
      </div>
    </fieldset>
  )
}
