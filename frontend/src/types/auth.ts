/** Signed-in user as returned by the backend. Roles and permissions are for UI gating only; the server re-checks. */
export interface UserProfile {
  id: string
  email: string
  full_name: string
  phone: string | null
  roles: string[]
  permissions: string[]
  created_at: string
}

export interface RegisterInput {
  email: string
  password: string
  full_name: string
}

export interface LoginInput {
  email: string
  password: string
}

export interface UpdateProfileInput {
  full_name: string
  /** null clears the phone number. */
  phone: string | null
}
