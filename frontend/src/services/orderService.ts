import { apiClient } from '@/services/apiClient'
import type {
  Checkout,
  OrderDetail,
  OrderSummary,
  PlaceOrderInput,
  PlaceOrderResult,
  VerifyPaymentInput,
} from '@/types/orders'

export async function placeOrder(input: PlaceOrderInput): Promise<PlaceOrderResult> {
  const { data } = await apiClient.post<PlaceOrderResult>('/orders', input)
  return data
}

export async function listOrders(): Promise<OrderSummary[]> {
  const { data } = await apiClient.get<OrderSummary[]>('/orders')
  return data
}

export async function getOrder(id: string): Promise<OrderDetail> {
  const { data } = await apiClient.get<OrderDetail>(`/orders/${id}`)
  return data
}

export async function cancelOrder(id: string, reason?: string): Promise<OrderDetail> {
  const { data } = await apiClient.post<OrderDetail>(`/orders/${id}/cancel`, { reason })
  return data
}

export async function startPaymentAttempt(id: string): Promise<Checkout> {
  const { data } = await apiClient.post<Checkout>(`/orders/${id}/payment-attempts`)
  return data
}

export async function verifyPayment(id: string, input: VerifyPaymentInput): Promise<OrderDetail> {
  const { data } = await apiClient.post<OrderDetail>(`/orders/${id}/payments/razorpay/verify`, input)
  return data
}
