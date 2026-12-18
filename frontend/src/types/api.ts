/** Error envelope returned by the backend for every non-2xx response. */
export interface ApiErrorBody {
  error: {
    code: string
    message: string
    details?: unknown
  }
}

/** Response of GET /api/health. */
export interface HealthResponse {
  status: 'ok'
}

/** Response of GET /api/health/ready. */
export interface ReadinessResponse {
  status: 'ok' | 'degraded'
  checks: {
    database: 'ok' | 'error'
  }
}
