import { useQuery } from '@tanstack/react-query'
import { fetchReadiness } from '@/services/systemService'

export const systemStatusQueryKey = ['system', 'readiness'] as const

/** Server state for backend readiness. Cached and refetched by TanStack Query. */
export function useSystemStatus() {
  return useQuery({
    queryKey: systemStatusQueryKey,
    queryFn: fetchReadiness,
    staleTime: 30_000,
  })
}
