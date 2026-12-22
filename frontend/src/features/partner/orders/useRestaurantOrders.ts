import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/restaurantOrderService'
import type { RestaurantOrderTarget } from '@/types/orders'

/** The statuses the kitchen works with. Closed and unpaid orders are not in the live queue. */
export const QUEUE_STATUSES = ['placed', 'confirmed', 'preparing', 'ready_for_pickup']

const queueKey = (restaurantId: string) => ['restaurant-orders', restaurantId, 'queue'] as const

export function useRestaurantQueue(restaurantId: string) {
  return useQuery({
    queryKey: queueKey(restaurantId),
    queryFn: () => api.listRestaurantOrders(restaurantId, QUEUE_STATUSES),
    enabled: Boolean(restaurantId),
    // New orders arrive without a page action, so the queue is re-read regularly. Real-time push comes in Phase 10.
    refetchInterval: 15_000,
  })
}

export function useRestaurantSummary(restaurantId: string, days: number) {
  return useQuery({
    queryKey: ['restaurant-orders', restaurantId, 'summary', days] as const,
    queryFn: () => api.getRestaurantSummary(restaurantId, days),
    enabled: Boolean(restaurantId),
  })
}

export function useOrderAction(restaurantId: string) {
  const queryClient = useQueryClient()
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['restaurant-orders', restaurantId] })
  }
  const status = useMutation({
    mutationFn: ({ orderId, to, reason }: { orderId: string; to: RestaurantOrderTarget; reason?: string }) =>
      api.updateRestaurantOrderStatus(restaurantId, orderId, to, reason),
    onSettled: refresh,
  })
  const delay = useMutation({
    mutationFn: ({ orderId, minutes }: { orderId: string; minutes: number }) =>
      api.addPreparationDelay(restaurantId, orderId, minutes),
    onSettled: refresh,
  })
  return { status, delay }
}
