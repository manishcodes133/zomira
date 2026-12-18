import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { env } from '@/config/env'
import { readCookie } from '@/utils/cookies'
import type { ApiErrorBody } from '@/types/api'

declare module 'axios' {
  interface AxiosRequestConfig {
    /** Set on the refresh call itself so a failed refresh cannot trigger another refresh. */
    skipAuthRefresh?: boolean
    /** Marks a request that has already been retried once after a refresh. */
    retriedAfterRefresh?: boolean
  }
}

/** Shared HTTP client. Feature services use this; UI components never call axios directly. */
export const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 10_000,
  headers: { Accept: 'application/json' },
  // Session cookies are HttpOnly and must travel with every request.
  withCredentials: true,
})

const CSRF_COOKIE = 'zomira_csrf'
const CSRF_HEADER = 'X-CSRF-Token'
const STATE_CHANGING_METHODS = new Set(['post', 'put', 'patch', 'delete'])

// Auth endpoints never trigger a silent refresh: a 401 there is a real answer, not an expired session.
const NO_REFRESH_PATHS = new Set(['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout'])

// Echo the CSRF cookie on state-changing requests (double-submit pattern checked by the backend).
apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const method = config.method?.toLowerCase() ?? 'get'
  if (STATE_CHANGING_METHODS.has(method)) {
    const token = readCookie(CSRF_COOKIE)
    if (token) config.headers.set(CSRF_HEADER, token)
  }
  return config
})

let refreshInFlight: Promise<void> | null = null

/** Rotates the refresh token. Concurrent callers share one request, so rotation never races itself. */
function refreshSession(): Promise<void> {
  refreshInFlight ??= apiClient
    .post('/auth/refresh', undefined, { skipAuthRefresh: true })
    .then(() => undefined)
    .finally(() => {
      refreshInFlight = null
    })
  return refreshInFlight
}

// On an expired access token, refresh once and replay the original request.
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config
    const path = config?.url ?? ''
    const shouldRefresh =
      error.response?.status === 401 &&
      config !== undefined &&
      !config.skipAuthRefresh &&
      !config.retriedAfterRefresh &&
      !NO_REFRESH_PATHS.has(path)

    if (!shouldRefresh || !config) throw error

    try {
      await refreshSession()
    } catch {
      throw error
    }
    config.retriedAfterRefresh = true
    return apiClient.request(config)
  },
)

/** Converts any thrown error into a human-readable message for the UI. */
export function getErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorBody> | undefined
    if (body?.error?.message) return body.error.message
    if (!error.response) return 'Unable to reach ZOMIRA servers. Check your connection and try again.'
  }
  return 'Something went wrong. Please try again.'
}

/** Stable machine-readable error code from the backend envelope (e.g. "email_taken"), if present. */
export function getErrorCode(error: unknown): string | undefined {
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorBody> | undefined
    return body?.error?.code
  }
  return undefined
}

/** Structured details from the error envelope, e.g. { missing: [...] } for an incomplete submission. */
export function getErrorDetails(error: unknown): unknown {
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorBody> | undefined
    return body?.error?.details
  }
  return undefined
}

/** True when the error is an HTTP 401, i.e. there is no valid session. */
export function isUnauthorized(error: unknown): boolean {
  return error instanceof AxiosError && error.response?.status === 401
}
