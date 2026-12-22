import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/notificationService'

export function useNotifications(enabled: boolean) {
  return useQuery({
    queryKey: ['notifications', 'list'],
    queryFn: () => api.listNotifications(30),
    enabled,
    // Live events refresh this list; the poll is only a safety net if the socket is down.
    refetchInterval: 60_000,
  })
}

export function useNotificationActions() {
  const queryClient = useQueryClient()
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ['notifications'] })
  const read = useMutation({ mutationFn: api.markNotificationRead, onSuccess: refresh })
  const readAll = useMutation({ mutationFn: api.markAllNotificationsRead, onSuccess: refresh })
  return { read, readAll }
}
