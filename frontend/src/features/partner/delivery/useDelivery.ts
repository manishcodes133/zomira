import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/deliveryService'

const keys = {
  partner: ['delivery', 'partner'] as const,
  offers: ['delivery', 'offers'] as const,
  deliveries: ['delivery', 'deliveries'] as const,
  stats: ['delivery', 'stats'] as const,
}

/** Polled: offers expire and new ones arrive without any page action. Real-time push comes in Phase 10. */
export function usePartner() {
  return useQuery({ queryKey: keys.partner, queryFn: api.getMyPartner, staleTime: 30_000 })
}

export function useOffers(enabled: boolean) {
  return useQuery({ queryKey: keys.offers, queryFn: api.listOffers, enabled, refetchInterval: 10_000 })
}

export function useDeliveries(enabled: boolean) {
  return useQuery({ queryKey: keys.deliveries, queryFn: api.listDeliveries, enabled, refetchInterval: 15_000 })
}

export function useDeliveryStats(enabled: boolean) {
  return useQuery({ queryKey: keys.stats, queryFn: api.getDeliveryStats, enabled })
}

/** Every change to the partner's work re-reads the lists, since one action can move several of them. */
export function useDeliveryActions() {
  const queryClient = useQueryClient()
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['delivery'] })
  }
  const apply = useMutation({ mutationFn: api.applyAsPartner, onSuccess: refresh })
  const availability = useMutation({ mutationFn: api.setAvailability, onSuccess: refresh })
  const location = useMutation({
    mutationFn: ({ latitude, longitude }: { latitude: number; longitude: number }) => api.shareLocation(latitude, longitude),
    onSuccess: refresh,
  })
  const accept = useMutation({ mutationFn: api.acceptOffer, onSettled: refresh })
  const decline = useMutation({ mutationFn: api.declineOffer, onSettled: refresh })
  const step = useMutation({
    mutationFn: ({ deliveryId, action, reason }: { deliveryId: string; action: 'pickup' | 'start' | 'release'; reason?: string }) =>
      api.deliveryAction(deliveryId, action, reason),
    onSettled: refresh,
  })
  const complete = useMutation({
    mutationFn: ({ deliveryId, cashCollected }: { deliveryId: string; cashCollected: boolean }) =>
      api.completeDelivery(deliveryId, cashCollected),
    onSettled: refresh,
  })
  return { apply, availability, location, accept, decline, step, complete }
}
