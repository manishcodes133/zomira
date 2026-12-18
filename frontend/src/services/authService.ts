import { apiClient, isUnauthorized } from '@/services/apiClient'
import type { LoginInput, RegisterInput, UserProfile } from '@/types/auth'

export async function register(input: RegisterInput): Promise<UserProfile> {
  const { data } = await apiClient.post<UserProfile>('/auth/register', input)
  return data
}

export async function login(input: LoginInput): Promise<UserProfile> {
  const { data } = await apiClient.post<UserProfile>('/auth/login', input)
  return data
}

export async function logout(): Promise<void> {
  await apiClient.post('/auth/logout')
}

/** Returns the signed-in user, or null when there is no valid session (not an error for the UI). */
export async function fetchCurrentUser(): Promise<UserProfile | null> {
  try {
    const { data } = await apiClient.get<UserProfile>('/users/me')
    return data
  } catch (error) {
    if (isUnauthorized(error)) return null
    throw error
  }
}
