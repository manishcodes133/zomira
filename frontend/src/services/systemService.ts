import { apiClient } from '@/services/apiClient'
import type { ReadinessResponse } from '@/types/api'

/** Checks backend readiness, including database connectivity. */
export async function fetchReadiness(): Promise<ReadinessResponse> {
  const { data } = await apiClient.get<ReadinessResponse>('/health/ready', {
    // Readiness returns 503 with a body when degraded; surface the body rather than throwing.
    validateStatus: (status) => status === 200 || status === 503,
  })
  return data
}
