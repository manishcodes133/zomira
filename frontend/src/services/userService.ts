import { apiClient } from '@/services/apiClient'
import type { UpdateProfileInput, UserProfile } from '@/types/auth'

export async function updateMyProfile(input: UpdateProfileInput): Promise<UserProfile> {
  const { data } = await apiClient.patch<UserProfile>('/users/me', input)
  return data
}
