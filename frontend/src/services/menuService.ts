import { apiClient } from '@/services/apiClient'
import type { Menu, MenuCategoryHeader, MenuItem, ItemInput, ItemPatch } from '@/types/menu'

const base = (restaurantId: string) => `/restaurants/${restaurantId}/menu`

export async function getMenu(restaurantId: string): Promise<Menu> {
  const { data } = await apiClient.get<Menu>(base(restaurantId))
  return data
}

// ---- Categories ----

export async function createCategory(
  restaurantId: string,
  input: { name: string; sort_order?: number },
): Promise<MenuCategoryHeader> {
  const { data } = await apiClient.post<MenuCategoryHeader>(`${base(restaurantId)}/categories`, input)
  return data
}

export async function updateCategory(
  restaurantId: string,
  categoryId: string,
  input: { name?: string; sort_order?: number },
): Promise<MenuCategoryHeader> {
  const { data } = await apiClient.patch<MenuCategoryHeader>(`${base(restaurantId)}/categories/${categoryId}`, input)
  return data
}

export async function deleteCategory(restaurantId: string, categoryId: string): Promise<void> {
  await apiClient.delete(`${base(restaurantId)}/categories/${categoryId}`)
}

// ---- Items ----

export async function createItem(restaurantId: string, input: ItemInput): Promise<MenuItem> {
  const { data } = await apiClient.post<MenuItem>(`${base(restaurantId)}/items`, input)
  return data
}

export async function updateItem(restaurantId: string, itemId: string, input: ItemPatch): Promise<MenuItem> {
  const { data } = await apiClient.patch<MenuItem>(`${base(restaurantId)}/items/${itemId}`, input)
  return data
}

export async function deleteItem(restaurantId: string, itemId: string): Promise<void> {
  await apiClient.delete(`${base(restaurantId)}/items/${itemId}`)
}

export async function uploadItemImage(restaurantId: string, itemId: string, file: File): Promise<MenuItem> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await apiClient.put<MenuItem>(`${base(restaurantId)}/items/${itemId}/image`, form)
  return data
}

export async function removeItemImage(restaurantId: string, itemId: string): Promise<MenuItem> {
  const { data } = await apiClient.delete<MenuItem>(`${base(restaurantId)}/items/${itemId}/image`)
  return data
}

export async function setInventory(
  restaurantId: string,
  itemId: string,
  input: { quantity: number | null; low_stock_threshold: number },
): Promise<MenuItem> {
  const { data } = await apiClient.put<MenuItem>(`${base(restaurantId)}/items/${itemId}/inventory`, input)
  return data
}

// ---- Variants ----

const itemUrl = (restaurantId: string, itemId: string) => `${base(restaurantId)}/items/${itemId}`

export async function createVariant(
  restaurantId: string,
  itemId: string,
  input: { name: string; price_delta?: string; is_available?: boolean },
): Promise<MenuItem> {
  const { data } = await apiClient.post<MenuItem>(`${itemUrl(restaurantId, itemId)}/variants`, input)
  return data
}

export async function updateVariant(
  restaurantId: string,
  itemId: string,
  variantId: string,
  input: { name?: string; price_delta?: string; is_available?: boolean },
): Promise<MenuItem> {
  const { data } = await apiClient.patch<MenuItem>(`${itemUrl(restaurantId, itemId)}/variants/${variantId}`, input)
  return data
}

export async function deleteVariant(restaurantId: string, itemId: string, variantId: string): Promise<void> {
  await apiClient.delete(`${itemUrl(restaurantId, itemId)}/variants/${variantId}`)
}

// ---- Add-on groups and add-ons ----

export async function createAddonGroup(
  restaurantId: string,
  itemId: string,
  input: { name: string; min_select: number; max_select: number },
): Promise<MenuItem> {
  const { data } = await apiClient.post<MenuItem>(`${itemUrl(restaurantId, itemId)}/addon-groups`, input)
  return data
}

export async function updateAddonGroup(
  restaurantId: string,
  itemId: string,
  groupId: string,
  input: { name?: string; min_select?: number; max_select?: number },
): Promise<MenuItem> {
  const { data } = await apiClient.patch<MenuItem>(`${itemUrl(restaurantId, itemId)}/addon-groups/${groupId}`, input)
  return data
}

export async function deleteAddonGroup(restaurantId: string, itemId: string, groupId: string): Promise<void> {
  await apiClient.delete(`${itemUrl(restaurantId, itemId)}/addon-groups/${groupId}`)
}

export async function createAddon(
  restaurantId: string,
  itemId: string,
  groupId: string,
  input: { name: string; price?: string; is_available?: boolean },
): Promise<MenuItem> {
  const { data } = await apiClient.post<MenuItem>(
    `${itemUrl(restaurantId, itemId)}/addon-groups/${groupId}/addons`,
    input,
  )
  return data
}

export async function updateAddon(
  restaurantId: string,
  itemId: string,
  groupId: string,
  addonId: string,
  input: { name?: string; price?: string; is_available?: boolean },
): Promise<MenuItem> {
  const { data } = await apiClient.patch<MenuItem>(
    `${itemUrl(restaurantId, itemId)}/addon-groups/${groupId}/addons/${addonId}`,
    input,
  )
  return data
}

export async function deleteAddon(
  restaurantId: string,
  itemId: string,
  groupId: string,
  addonId: string,
): Promise<void> {
  await apiClient.delete(`${itemUrl(restaurantId, itemId)}/addon-groups/${groupId}/addons/${addonId}`)
}
