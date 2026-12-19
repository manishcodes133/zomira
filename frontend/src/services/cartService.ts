import { apiClient } from '@/services/apiClient'
import type { Cart, CartItemInput } from '@/types/commerce'

export async function getCart(): Promise<Cart> {
  const { data } = await apiClient.get<Cart>('/cart')
  return data
}

export async function addCartItem(input: CartItemInput): Promise<Cart> {
  const { data } = await apiClient.post<Cart>('/cart/items', input)
  return data
}

export async function updateCartItem(lineId: string, quantity: number): Promise<Cart> {
  const { data } = await apiClient.patch<Cart>(`/cart/items/${lineId}`, { quantity })
  return data
}

export async function removeCartItem(lineId: string): Promise<Cart> {
  const { data } = await apiClient.delete<Cart>(`/cart/items/${lineId}`)
  return data
}

export async function clearCart(): Promise<void> {
  await apiClient.delete('/cart')
}
