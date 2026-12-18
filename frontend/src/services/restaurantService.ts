import { apiClient } from '@/services/apiClient'
import type { CatalogItem, OperatingHours, Page, Restaurant, RestaurantInput } from '@/types/restaurant'

// ---- Owner / staff ----

export async function listMyRestaurants(limit = 20, offset = 0): Promise<Page<Restaurant>> {
  const { data } = await apiClient.get<Page<Restaurant>>('/restaurants/mine', { params: { limit, offset } })
  return data
}

export async function getRestaurant(id: string): Promise<Restaurant> {
  const { data } = await apiClient.get<Restaurant>(`/restaurants/${id}`)
  return data
}

export async function createRestaurant(input: RestaurantInput): Promise<Restaurant> {
  const { data } = await apiClient.post<Restaurant>('/restaurants', input)
  return data
}

export async function updateRestaurant(id: string, input: RestaurantInput): Promise<Restaurant> {
  const { data } = await apiClient.patch<Restaurant>(`/restaurants/${id}`, input)
  return data
}

export async function submitRestaurant(id: string): Promise<Restaurant> {
  const { data } = await apiClient.post<Restaurant>(`/restaurants/${id}/submit`)
  return data
}

export async function replaceOperatingHours(id: string, days: OperatingHours[]): Promise<Restaurant> {
  const { data } = await apiClient.put<Restaurant>(`/restaurants/${id}/hours`, { days })
  return data
}

export async function setRestaurantCategories(id: string, ids: string[]): Promise<Restaurant> {
  const { data } = await apiClient.put<Restaurant>(`/restaurants/${id}/categories`, { ids })
  return data
}

export async function setRestaurantCuisines(id: string, ids: string[]): Promise<Restaurant> {
  const { data } = await apiClient.put<Restaurant>(`/restaurants/${id}/cuisines`, { ids })
  return data
}

export async function setAvailability(id: string, isAcceptingOrders: boolean): Promise<Restaurant> {
  const { data } = await apiClient.patch<Restaurant>(`/restaurants/${id}/availability`, {
    is_accepting_orders: isAcceptingOrders,
  })
  return data
}

// ---- Platform review ----

export type ReviewStatusFilter = 'pending_approval' | 'approved' | 'rejected' | 'suspended' | 'draft'

export async function listForReview(status: ReviewStatusFilter, limit = 50): Promise<Page<Restaurant>> {
  const { data } = await apiClient.get<Page<Restaurant>>('/admin/restaurants', { params: { status, limit } })
  return data
}

export async function approveRestaurant(id: string): Promise<Restaurant> {
  const { data } = await apiClient.post<Restaurant>(`/admin/restaurants/${id}/approve`)
  return data
}

export async function rejectRestaurant(id: string, reason: string): Promise<Restaurant> {
  const { data } = await apiClient.post<Restaurant>(`/admin/restaurants/${id}/reject`, { reason })
  return data
}

export async function suspendRestaurant(id: string, reason: string): Promise<Restaurant> {
  const { data } = await apiClient.post<Restaurant>(`/admin/restaurants/${id}/suspend`, { reason })
  return data
}

export async function reactivateRestaurant(id: string): Promise<Restaurant> {
  const { data } = await apiClient.post<Restaurant>(`/admin/restaurants/${id}/reactivate`)
  return data
}

// ---- Catalog (reference data) ----

export async function listCategories(): Promise<CatalogItem[]> {
  const { data } = await apiClient.get<CatalogItem[]>('/catalog/categories')
  return data
}

export async function listCuisines(): Promise<CatalogItem[]> {
  const { data } = await apiClient.get<CatalogItem[]>('/catalog/cuisines')
  return data
}
