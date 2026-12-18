import type { DiscoveryFilters, SortKey } from '@/types/discovery'

export const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'name', label: 'Name A to Z' },
  { value: 'prep_time', label: 'Fastest prep' },
  { value: 'price_low', label: 'Price: low to high' },
  { value: 'price_high', label: 'Price: high to low' },
]

export const PRICE_LABELS: Record<number, string> = { 1: '₹', 2: '₹₹', 3: '₹₹₹', 4: '₹₹₹₹' }

const SORT_KEYS = new Set<string>(SORT_OPTIONS.map((option) => option.value))
const MAX_Q = 100

/** Filters live in the URL, so a filtered listing can be shared, bookmarked and reloaded. */
export function filtersFromParams(params: URLSearchParams): DiscoveryFilters {
  const sortParam = params.get('sort') ?? 'name'
  return {
    q: (params.get('q') ?? '').slice(0, MAX_Q),
    cuisine: params.getAll('cuisine').filter(Boolean),
    category: params.getAll('category').filter(Boolean),
    price: params
      .getAll('price')
      .map(Number)
      .filter((price) => Number.isInteger(price) && price >= 1 && price <= 4),
    has_veg: params.get('has_veg') === 'true',
    open_now: params.get('open_now') === 'true',
    sort: SORT_KEYS.has(sortParam) ? (sortParam as SortKey) : 'name',
  }
}

/** Writes filters back to the URL. Defaults are left out so clean URLs stay clean. */
export function paramsFromFilters(filters: DiscoveryFilters): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.q.trim()) params.set('q', filters.q.trim())
  filters.cuisine.forEach((slug) => params.append('cuisine', slug))
  filters.category.forEach((slug) => params.append('category', slug))
  filters.price.forEach((price) => params.append('price', String(price)))
  if (filters.has_veg) params.set('has_veg', 'true')
  if (filters.open_now) params.set('open_now', 'true')
  if (filters.sort !== 'name') params.set('sort', filters.sort)
  return params
}

export function toggleValue<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value]
}
