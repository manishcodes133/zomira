import { useEffect, type ReactNode } from 'react'
import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useCurrentUser } from '@/features/auth/useAuth'
import { realtime, type RealtimeEvent } from '@/services/realtimeClient'

/** Connects the socket while someone is signed in, and turns events into cache refreshes. */
export function RealtimeProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const { data: user } = useCurrentUser()
  const signedIn = Boolean(user)

  useEffect(() => {
    if (!signedIn) return
    realtime.connect()
    const off = realtime.onEvent((event) => applyEvent(queryClient, event))
    return () => {
      off()
      realtime.disconnect()
    }
  }, [signedIn, queryClient])

  return children
}

/** Events say what changed; the server copy is what gets shown. Refreshing is cheap and never shows stale data. */
function applyEvent(queryClient: QueryClient, event: RealtimeEvent): void {
  const refresh = (queryKey: readonly unknown[]) => void queryClient.invalidateQueries({ queryKey })
  switch (event.type) {
    case 'notification': {
      refresh(['notifications'])
      const kind = String(event.data.kind ?? '')
      if (kind.startsWith('delivery.')) refresh(['delivery'])
      if (kind.startsWith('order.')) refresh(['orders'])
      if (kind.startsWith('restaurant.')) refresh(['restaurant-orders'])
      return
    }
    case 'order.status':
      refresh(['orders'])
      if (event.topic?.startsWith('restaurant:')) refresh(['restaurant-orders', event.topic.slice('restaurant:'.length)])
      return
    case 'delivery.status':
      refresh(['orders'])
      refresh(['delivery'])
      return
    case 'resync':
      refresh(['orders'])
      refresh(['notifications'])
      refresh(['delivery'])
      refresh(['restaurant-orders'])
      return
    default:
      return
  }
}
