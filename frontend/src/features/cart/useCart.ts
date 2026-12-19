import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import * as api from '@/services/cartService'
import type { Cart, CartItemInput } from '@/types/commerce'

export const cartKey = ['cart'] as const

export function useCart(enabled = true) {
  return useQuery({ queryKey: cartKey, queryFn: api.getCart, enabled, staleTime: 30_000 })
}

/** Every cart change also makes any checkout quote stale, so quotes are refetched. */
function applyCart(queryClient: QueryClient, cart: Cart) {
  queryClient.setQueryData(cartKey, cart)
  void queryClient.invalidateQueries({ queryKey: ['checkout'] })
}

export function useAddToCart() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: CartItemInput) => api.addCartItem(input),
    onSuccess: (cart) => applyCart(queryClient, cart),
  })
}

export function useUpdateCartLine() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ lineId, quantity }: { lineId: string; quantity: number }) => api.updateCartItem(lineId, quantity),
    onSuccess: (cart) => applyCart(queryClient, cart),
  })
}

export function useRemoveCartLine() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (lineId: string) => api.removeCartItem(lineId),
    onSuccess: (cart) => applyCart(queryClient, cart),
  })
}

export function useClearCart() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.clearCart,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cartKey })
      void queryClient.invalidateQueries({ queryKey: ['checkout'] })
    },
  })
}
