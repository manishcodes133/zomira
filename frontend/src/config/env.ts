/**
 * Typed access to build-time environment variables.
 * Only VITE_* variables are exposed to the browser bundle. Never put secrets here.
 */
export const env = {
  /** Base path for API calls. "/api" is proxied to the backend in development and by Nginx in production. */
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? '/api',
} as const
