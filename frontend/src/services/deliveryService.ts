import { apiClient } from '@/services/apiClient'
import type { Delivery, DeliveryOffer, DeliveryStats, Partner, PartnerApplicationInput } from '@/types/delivery'

/** Returns null when the signed-in user has not applied to deliver yet. */
export async function getMyPartner(): Promise<Partner | null> {
  try {
    const { data } = await apiClient.get<Partner>('/delivery/partner')
    return data
  } catch (error) {
    if (isNotFound(error)) return null
    throw error
  }
}

function isNotFound(error: unknown): boolean {
  return typeof error === 'object' && error !== null && 'response' in error && (error as { response?: { status?: number } }).response?.status === 404
}

export async function applyAsPartner(input: PartnerApplicationInput): Promise<Partner> {
  const { data } = await apiClient.post<Partner>('/delivery/partner', input)
  return data
}

export async function setAvailability(online: boolean): Promise<Partner> {
  const { data } = await apiClient.post<Partner>('/delivery/partner/availability', { online })
  return data
}

export async function shareLocation(latitude: number, longitude: number): Promise<Partner> {
  const { data } = await apiClient.post<Partner>('/delivery/partner/location', { latitude, longitude })
  return data
}

export async function listOffers(): Promise<DeliveryOffer[]> {
  const { data } = await apiClient.get<DeliveryOffer[]>('/delivery/offers')
  return data
}

export async function acceptOffer(offerId: string): Promise<Delivery> {
  const { data } = await apiClient.post<Delivery>(`/delivery/offers/${offerId}/accept`)
  return data
}

export async function declineOffer(offerId: string): Promise<void> {
  await apiClient.post(`/delivery/offers/${offerId}/decline`)
}

export async function listDeliveries(): Promise<Delivery[]> {
  const { data } = await apiClient.get<Delivery[]>('/delivery/deliveries')
  return data
}

export async function deliveryAction(
  deliveryId: string,
  action: 'pickup' | 'start' | 'release',
  reason?: string,
): Promise<Delivery> {
  const body = action === 'release' ? { reason } : undefined
  const { data } = await apiClient.post<Delivery>(`/delivery/deliveries/${deliveryId}/${action}`, body)
  return data
}

export async function completeDelivery(deliveryId: string, cashCollected: boolean): Promise<Delivery> {
  const { data } = await apiClient.post<Delivery>(`/delivery/deliveries/${deliveryId}/complete`, {
    cash_collected: cashCollected,
  })
  return data
}

export async function getDeliveryStats(): Promise<DeliveryStats> {
  const { data } = await apiClient.get<DeliveryStats>('/delivery/stats')
  return data
}
