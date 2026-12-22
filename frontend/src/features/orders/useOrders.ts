import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/orderService'
import type { OrderDetail, PlaceOrderInput, VerifyPaymentInput } from '@/types/orders'

export const ordersKey = ['orders'] as const

export function useOrders() {
  return useQuery({ queryKey: ordersKey, queryFn: api.listOrders })
}

export function useOrder(id: string | undefined) {
  return useQuery({
    queryKey: [...ordersKey, id] as const,
    queryFn: () => api.getOrder(id ?? ''),
    enabled: Boolean(id),
    // Payment and restaurant updates arrive while the page is open, so the status is re-read regularly.
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === 'delivered' || status === 'cancelled' || status === 'refunded' ? false : 15_000
    },
  })
}

/** Placing, paying and cancelling all change the cart, the order list and the order itself. */
function useOrderMutation<TInput, TResult>(mutationFn: (input: TInput) => Promise<TResult>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ordersKey })
      void queryClient.invalidateQueries({ queryKey: ['cart'] })
    },
  })
}

export function usePlaceOrder() {
  return useOrderMutation((input: PlaceOrderInput) => api.placeOrder(input))
}

export function useStartPaymentAttempt() {
  return useOrderMutation((id: string) => api.startPaymentAttempt(id))
}

export function useVerifyPayment() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: VerifyPaymentInput }) => api.verifyPayment(id, input),
    onSuccess: (order: OrderDetail) => {
      queryClient.setQueryData([...ordersKey, order.id], order)
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ordersKey })
    },
  })
}

export function useCancelOrder() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason?: string }) => api.cancelOrder(id, reason),
    onSuccess: (order: OrderDetail) => {
      queryClient.setQueryData([...ordersKey, order.id], order)
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ordersKey })
    },
  })
}
