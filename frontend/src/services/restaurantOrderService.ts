import { apiClient } from '@/services/apiClient'
import type { OrderDetail, RestaurantOrderTarget, RestaurantSummary } from '@/types/orders'

const base = (restaurantId: string) => `/restaurants/${restaurantId}/orders`

export async function listRestaurantOrders(restaurantId: string, statuses: string[]): Promise<OrderDetail[]> {
  const { data } = await apiClient.get<OrderDetail[]>(base(restaurantId), {
    params: { status: statuses },
    paramsSerializer: { indexes: null },
  })
  return data
}

export async function updateRestaurantOrderStatus(
  restaurantId: string,
  orderId: string,
  toStatus: RestaurantOrderTarget,
  reason?: string,
): Promise<OrderDetail> {
  const { data } = await apiClient.post<OrderDetail>(`${base(restaurantId)}/${orderId}/status`, {
    to_status: toStatus,
    reason,
  })
  return data
}

export async function addPreparationDelay(restaurantId: string, orderId: string, minutes: number): Promise<OrderDetail> {
  const { data } = await apiClient.post<OrderDetail>(`${base(restaurantId)}/${orderId}/delay`, { minutes })
  return data
}

export async function getRestaurantSummary(restaurantId: string, days: number): Promise<RestaurantSummary> {
  const { data } = await apiClient.get<RestaurantSummary>(`${base(restaurantId)}/summary`, { params: { days } })
  return data
}
