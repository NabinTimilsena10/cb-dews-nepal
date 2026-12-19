/**
 * Talks to the Django API. Every request goes through getJson(), so the base URL and the
 * error handling are in one place.
 */

/** From web/.env.local (VITE_API_BASE_URL), otherwise the local Docker backend. */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '')

/** A failed request. status 0 = the server could not be reached (offline, backend down). */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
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
