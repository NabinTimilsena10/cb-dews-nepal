/**
 * Talks to the Django API. Every request goes through getJson(), so the base URL and the
 * error handling are in one place.
 */

/** From web/.env.local (VITE_API_BASE_URL), otherwise the local Docker backend. */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '')

/**
 * A failed request. status 0 = the server could not be reached (offline, backend down).
 * retryAfter = seconds to wait after a rate limit (HTTP 429).
 * body = the server's JSON answer, e.g. {"title_en": ["This field is required."]}.
 */
export class ApiError extends Error {
  readonly status: number
  readonly retryAfter?: number
  readonly body?: unknown

  constructor(status: number, message: string, extra: { retryAfter?: number; body?: unknown } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.retryAfter = extra.retryAfter
    this.body = extra.body
  }

  /** Field errors from a 400 answer as { field: "message" } ("non_field_errors" and "detail" included). */
  fieldErrors(): Record<string, string> {
    if (this.status !== 400 || typeof this.body !== 'object' || this.body === null) return {}
    const errors: Record<string, string> = {}
    for (const [field, value] of Object.entries(this.body)) {
      errors[field] = Array.isArray(value) ? value.map(String).join(' ') : String(value)
    }
    return errors
  }
}

/** Turn a non-OK response into an ApiError with the server's message and Retry-After. */
export async function errorFromResponse(response: Response): Promise<ApiError> {
  let body: unknown = undefined
  try {
    body = await response.json()
  } catch {
    // not JSON (e.g. an HTML error page): keep the status only
  }
  const detail =
    typeof body === 'object' && body !== null && 'detail' in body && typeof body.detail === 'string' ? body.detail : undefined
  let retryAfter: number | undefined
  const header = Number(response.headers.get('Retry-After'))
  if (header > 0) retryAfter = header
  else if (response.status === 429) {
    // Django REST framework says "Expected available in 42 seconds." if the header is hidden.
    const match = /(\d+) seconds?/.exec(detail ?? '')
    if (match) retryAfter = Number(match[1])
  }
  return new ApiError(response.status, detail ?? `HTTP ${response.status}`, { retryAfter, body })
}

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch(API_BASE_URL + path, { headers: { Accept: 'application/json' }, signal })
  } catch (error) {
    if (signal?.aborted) throw error // the page no longer needs it; not an error to show
    throw new ApiError(0, `Cannot reach the server at ${API_BASE_URL}`)
  }
  if (!response.ok) {
    throw new ApiError(response.status, `${path} answered HTTP ${response.status}`)
  }
  return (await response.json()) as T
}
