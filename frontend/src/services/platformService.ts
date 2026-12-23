import { apiClient } from '@/services/apiClient'
import type { Page } from '@/types/restaurant'
import type {
  AdminUser,
  AuditEntry,
  CommissionRow,
  Coupon,
  CouponInput,
  Dashboard,
  DeliveryPartnerReview,
  MonitorOrder,
  MonitorPayment,
  MonitorRefund,
} from '@/types/platform'

const ADMIN = '/admin'

export async function getDashboard(days: number): Promise<Dashboard> {
  const { data } = await apiClient.get<Dashboard>(`${ADMIN}/dashboard`, { params: { days } })
  return data
}

export async function listUsers(q: string, role: string): Promise<Page<AdminUser>> {
  const { data } = await apiClient.get<Page<AdminUser>>(`${ADMIN}/users`, {
    params: { q: q || undefined, role: role || undefined, limit: 50 },
  })
  return data
}

export async function setUserActive(userId: string, active: boolean, reason?: string): Promise<AdminUser> {
  const path = active ? `${ADMIN}/users/${userId}/reactivate` : `${ADMIN}/users/${userId}/suspend`
  const { data } = await apiClient.post<AdminUser>(path, active ? undefined : { reason })
  return data
}

export async function listCoupons(): Promise<Page<Coupon>> {
  const { data } = await apiClient.get<Page<Coupon>>(`${ADMIN}/coupons`, { params: { limit: 100 } })
  return data
}

export async function createCoupon(input: CouponInput): Promise<Coupon> {
  const { data } = await apiClient.post<Coupon>(`${ADMIN}/coupons`, input)
  return data
}

export async function setCouponActive(couponId: string, isActive: boolean): Promise<Coupon> {
  const { data } = await apiClient.patch<Coupon>(`${ADMIN}/coupons/${couponId}`, { is_active: isActive })
  return data
}

export async function getDefaultCommission(): Promise<string> {
  const { data } = await apiClient.get<{ default_commission_percent: string }>(`${ADMIN}/settings`)
  return data.default_commission_percent
}

export async function setDefaultCommission(percent: string): Promise<string> {
  const { data } = await apiClient.put<{ default_commission_percent: string }>(`${ADMIN}/settings`, {
    default_commission_percent: percent,
  })
  return data.default_commission_percent
}

export async function listCommissions(): Promise<Page<CommissionRow>> {
  const { data } = await apiClient.get<Page<CommissionRow>>(`${ADMIN}/commissions`, { params: { limit: 100 } })
  return data
}

/** Pass null to remove the override so the platform default applies again. */
export async function setRestaurantCommission(restaurantId: string, percent: string | null): Promise<void> {
  await apiClient.put(`${ADMIN}/restaurants/${restaurantId}/commission`, { percent })
}

export async function listOrders(status: string): Promise<MonitorOrder[]> {
  const { data } = await apiClient.get<MonitorOrder[]>(`${ADMIN}/orders`, { params: { status: status || undefined, limit: 100 } })
  return data
}

export async function listPayments(): Promise<MonitorPayment[]> {
  const { data } = await apiClient.get<MonitorPayment[]>(`${ADMIN}/payments`, { params: { limit: 100 } })
  return data
}

export async function listRefunds(): Promise<MonitorRefund[]> {
  const { data } = await apiClient.get<MonitorRefund[]>(`${ADMIN}/refunds`, { params: { limit: 100 } })
  return data
}

export async function listAudit(entityType: string): Promise<Page<AuditEntry>> {
  const { data } = await apiClient.get<Page<AuditEntry>>(`${ADMIN}/audit-logs`, {
    params: { entity_type: entityType || undefined, limit: 100 },
  })
  return data
}

export async function listDeliveryPartners(status: string): Promise<Page<DeliveryPartnerReview>> {
  const { data } = await apiClient.get<Page<DeliveryPartnerReview>>(`${ADMIN}/delivery-partners`, {
    params: { status: status || undefined, limit: 50 },
  })
  return data
}

export type PartnerAction = 'approve' | 'reject' | 'suspend' | 'reinstate'

export async function actOnPartner(partnerId: string, action: PartnerAction, reason?: string): Promise<DeliveryPartnerReview> {
  const body = action === 'reject' || action === 'suspend' ? { reason } : undefined
  const { data } = await apiClient.post<DeliveryPartnerReview>(`${ADMIN}/delivery-partners/${partnerId}/${action}`, body)
  return data
}
