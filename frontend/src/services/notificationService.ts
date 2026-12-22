import { apiClient } from '@/services/apiClient'

export interface NotificationItem {
  id: string
  kind: string
  title: string
  body: string
  data: Record<string, unknown>
  created_at: string
  read_at: string | null
}

export interface NotificationList {
  items: NotificationItem[]
  unread_count: number
}

export async function listNotifications(limit = 30): Promise<NotificationList> {
  const { data } = await apiClient.get<NotificationList>('/notifications', { params: { limit } })
  return data
}

export async function markNotificationRead(id: string): Promise<NotificationItem> {
  const { data } = await apiClient.post<NotificationItem>(`/notifications/${id}/read`)
  return data
}

export async function markAllNotificationsRead(): Promise<number> {
  const { data } = await apiClient.post<{ updated: number }>('/notifications/read-all')
  return data.updated
}
