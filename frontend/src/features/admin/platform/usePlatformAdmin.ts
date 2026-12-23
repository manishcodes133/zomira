import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/platformService'
import type { PartnerAction } from '@/services/platformService'
import type { CouponInput } from '@/types/platform'

export const platformKeys = {
  all: ['admin', 'platform'] as const,
  dashboard: (days: number) => ['admin', 'platform', 'dashboard', days] as const,
  users: (q: string, role: string) => ['admin', 'platform', 'users', q, role] as const,
  coupons: ['admin', 'platform', 'coupons'] as const,
  commissionSettings: ['admin', 'platform', 'commission-settings'] as const,
  commissions: ['admin', 'platform', 'commissions'] as const,
  orders: (status: string) => ['admin', 'platform', 'orders', status] as const,
  payments: ['admin', 'platform', 'payments'] as const,
  refunds: ['admin', 'platform', 'refunds'] as const,
  audit: (entityType: string) => ['admin', 'platform', 'audit', entityType] as const,
  partners: (status: string) => ['admin', 'platform', 'partners', status] as const,
}

export function useDashboard(days: number) {
  return useQuery({ queryKey: platformKeys.dashboard(days), queryFn: () => api.getDashboard(days) })
}

export function useAdminUsers(q: string, role: string) {
  return useQuery({ queryKey: platformKeys.users(q, role), queryFn: () => api.listUsers(q, role) })
}

export function useSetUserActive() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: { userId: string; active: boolean; reason?: string }) =>
      api.setUserActive(input.userId, input.active, input.reason),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['admin', 'platform', 'users'] }),
  })
}

export function useCoupons() {
  return useQuery({ queryKey: platformKeys.coupons, queryFn: api.listCoupons })
}

export function useCreateCoupon() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: CouponInput) => api.createCoupon(input),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: platformKeys.coupons }),
  })
}

export function useSetCouponActive() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: { couponId: string; active: boolean }) => api.setCouponActive(input.couponId, input.active),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: platformKeys.coupons }),
  })
}

export function useDefaultCommission() {
  return useQuery({ queryKey: platformKeys.commissionSettings, queryFn: api.getDefaultCommission })
}

export function useSetDefaultCommission() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (percent: string) => api.setDefaultCommission(percent),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: platformKeys.all }),
  })
}

export function useCommissions() {
  return useQuery({ queryKey: platformKeys.commissions, queryFn: api.listCommissions })
}

export function useSetRestaurantCommission() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: { restaurantId: string; percent: string | null }) =>
      api.setRestaurantCommission(input.restaurantId, input.percent),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: platformKeys.commissions }),
  })
}

export function useMonitorOrders(status: string) {
  return useQuery({ queryKey: platformKeys.orders(status), queryFn: () => api.listOrders(status) })
}

export function useMonitorPayments() {
  return useQuery({ queryKey: platformKeys.payments, queryFn: api.listPayments })
}

export function useMonitorRefunds() {
  return useQuery({ queryKey: platformKeys.refunds, queryFn: api.listRefunds })
}

export function useAuditLog(entityType: string) {
  return useQuery({ queryKey: platformKeys.audit(entityType), queryFn: () => api.listAudit(entityType) })
}

export function useDeliveryPartners(status: string) {
  return useQuery({ queryKey: platformKeys.partners(status), queryFn: () => api.listDeliveryPartners(status) })
}

export function usePartnerAction() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: { partnerId: string; action: PartnerAction; reason?: string }) =>
      api.actOnPartner(input.partnerId, input.action, input.reason),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['admin', 'platform', 'partners'] }),
  })
}
