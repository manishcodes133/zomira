import { apiClient } from '@/services/apiClient'
import type { DiscoveryFilters, Home, RestaurantDetail, RestaurantPage } from '@/types/discovery'

export async function getHome(): Promise<Home> {
  const { data } = await apiClient.get<Home>('/public/home')
  return data
}

/** Builds the query string the backend expects: repeated keys for lists, booleans only when on. */
export function toSearchParams(filters: DiscoveryFilters, limit: number, offset: number): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.q.trim()) params.set('q', filters.q.trim())
  filters.cuisine.forEach((slug) => params.append('cuisine', slug))
  filters.category.forEach((slug) => params.append('category', slug))
  filters.price.forEach((price) => params.append('price', String(price)))
  if (filters.has_veg) params.set('has_veg', 'true')
  if (filters.open_now) params.set('open_now', 'true')
  params.set('sort', filters.sort)
  params.set('limit', String(limit))
  params.set('offset', String(offset))
  return params
}

export async function searchRestaurants(
  filters: DiscoveryFilters,
  limit: number,
  offset: number,
): Promise<RestaurantPage> {
  const { data } = await apiClient.get<RestaurantPage>('/public/restaurants', {
    params: toSearchParams(filters, limit, offset),
  })
  return data
}

export async function getRestaurantDetail(slug: string): Promise<RestaurantDetail> {
  const { data } = await apiClient.get<RestaurantDetail>(`/public/restaurants/${encodeURIComponent(slug)}`)
  return data
}

// ---- Favourites (signed-in customers) ----

export async function listFavourites(limit: number, offset: number): Promise<RestaurantPage> {
  const { data } = await apiClient.get<RestaurantPage>('/favourites', { params: { limit, offset } })
  return data
}

export async function saveFavourite(restaurantId: string): Promise<void> {
  await apiClient.put(`/favourites/${restaurantId}`)
}

export async function removeFavourite(restaurantId: string): Promise<void> {
  await apiClient.delete(`/favourites/${restaurantId}`)
}
