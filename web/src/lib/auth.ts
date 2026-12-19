/**
 * Dashboard login in the browser (backend: apps/accounts/web_auth.py).
 *
 * - The ACCESS token (valid 15 minutes) is kept only in this module's memory: never in
 *   localStorage or a cookie that scripts can read. It is gone when the tab is closed.
 * - The REFRESH token is in an httpOnly cookie. JavaScript cannot read it at all; the
 *   browser sends it only to /api/auth/web/.
 * - After a page reload there is no access token, so refreshSession() swaps the cookie for
 *   a new one. If that fails, the person is simply logged out.
 * - apiRequest() is used for every dashboard API call: it adds the token, renews it shortly
 *   before it expires (or after a 401), and ends the session cleanly if renewing fails.
 * - Every POST to /api/auth/web/ carries the CSRF token (X-CSRFToken header).
 */
import { API_BASE_URL, ApiError, errorFromResponse } from './api'

export type Role = 'CITIZEN' | 'COORDINATOR' | 'AUTHORITY' | 'ADMIN'

export interface SessionUser {
  id: number
  phone: string
  full_name: string
  email: string
  role: Role
  preferred_language: 'en' | 'ne'
  is_staff: boolean
}

export interface Session {
  access: string
  user: SessionUser
}

/** Renew the access token when less than this is left, so it never expires mid-request. */
export const EXPIRY_MARGIN_MS = 30_000

let session: Session | null = null
let csrfToken: string | null = null
let refreshing: Promise<Session | null> | null = null
const listeners = new Set<(session: Session | null) => void>()

export function getSession(): Session | null {
  return session
}

/** Called with the new session (or null) whenever someone logs in, is refreshed or logs out. */
export function onSessionChange(listener: (session: Session | null) => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

function setSession(next: Session | null) {
  session = next
  listeners.forEach((listener) => listener(next))
}

/** Roles that may open the dashboard. Coordinators can only read. */
export function canReadDashboard(role: Role): boolean {
  return role === 'COORDINATOR' || role === 'AUTHORITY' || role === 'ADMIN'
}

export function canChangeAlerts(role: Role): boolean {
  return role === 'AUTHORITY' || role === 'ADMIN'
}

/** When the token expires (ms since 1970), read from its "exp" claim; null if unreadable. */
export function tokenExpiresAt(token: string): number | null {
  try {
    const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { exp } = JSON.parse(atob(payload)) as { exp?: unknown }
    return typeof exp === 'number' ? exp * 1000 : null
  } catch {
    return null
  }
}

export function needsRefresh(token: string, now: number = Date.now()): boolean {
  const expiresAt = tokenExpiresAt(token)
  return expiresAt === null || expiresAt - now < EXPIRY_MARGIN_MS
}

// --- Talking to the server ---

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(API_BASE_URL + path, init)
  } catch (error) {
    if (init.signal?.aborted) throw error
    throw new ApiError(0, `Cannot reach the server at ${API_BASE_URL}`)
  }
}

async function getCsrfToken(renew: boolean): Promise<string> {
  if (csrfToken && !renew) return csrfToken
  const response = await send('/api/auth/web/csrf/', { credentials: 'include', headers: { Accept: 'application/json' } })
  if (!response.ok) throw await errorFromResponse(response)
  csrfToken = ((await response.json()) as { csrf_token: string }).csrf_token
  return csrfToken
}

async function isCsrfFailure(response: Response): Promise<boolean> {
  try {
    const body = (await response.clone().json()) as { detail?: string }
    return response.status === 403 && (body.detail ?? '').startsWith('CSRF')
  } catch {
    return false
  }
}

/** POST to a cookie endpoint with the CSRF token. If the server rejects the token (e.g.
    the csrftoken cookie was cleared), get a new one and try once more. */
async function postWithCsrf(path: string, body?: unknown): Promise<Response> {
  let response: Response | undefined
  for (const renew of [false, true]) {
    response = await send(path, {
      method: 'POST',
      credentials: 'include', // send and receive the cookies
      headers: { Accept: 'application/json', 'Content-Type': 'application/json', 'X-CSRFToken': await getCsrfToken(renew) },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    if (!(await isCsrfFailure(response))) break
  }
  return response!
}

// --- Public functions ---

/** Log in. Throws ApiError: 400/401 wrong phone or password, 429 too many attempts (retryAfter). */
export async function login(phone: string, password: string): Promise<Session> {
  const response = await postWithCsrf('/api/auth/web/login/', { phone, password })
  if (!response.ok) throw await errorFromResponse(response)
  const next = (await response.json()) as Session
  setSession(next)
  return next
}

/**
 * Get a new access token from the refresh cookie. Returns null (and logs out) if the cookie
 * is missing, expired or cancelled. Only ONE refresh runs at a time: callers that ask while
 * one is running share its result. This matters because each refresh replaces the cookie,
 * so a second parallel refresh would send an already-cancelled cookie and fail.
 * Other failures (offline, 429, server error) throw and keep the current state.
 */
export function refreshSession(): Promise<Session | null> {
  refreshing ??= (async () => {
    try {
      const response = await postWithCsrf('/api/auth/web/refresh/')
      if (response.ok) {
        const next = (await response.json()) as Session
        setSession(next)
        return next
      }
      if (response.status === 401 || response.status === 403) {
        setSession(null)
        return null
      }
      throw await errorFromResponse(response)
    } finally {
      refreshing = null
    }
  })()
  return refreshing
}

/** Log out: forget the token at once, then ask the server to cancel the cookie. */
export async function logout(): Promise<void> {
  setSession(null)
  try {
    await postWithCsrf('/api/auth/web/logout/')
  } catch {
    // Offline: the token is already forgotten here; the cookie expires on its own.
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  /** 'blob' for files, e.g. the private report photos (they need the login token too). */
  responseType?: 'json' | 'blob'
}

/** Call a dashboard API endpoint as the logged-in user. Throws ApiError (401 = logged out). */
export async function apiRequest<T>(path: string, { method = 'GET', body, signal, responseType = 'json' }: RequestOptions = {}): Promise<T> {
  let current = session
  if (!current || needsRefresh(current.access)) current = await refreshSession()
  if (!current) throw new ApiError(401, 'Not logged in')

  const call = (token: string) =>
    send(path, {
      method,
      signal,
      headers: {
        Accept: responseType === 'blob' ? '*/*' : 'application/json',
        Authorization: `Bearer ${token}`,
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })

  let response = await call(current.access)
  if (response.status === 401) {
    // The token was refused (e.g. cancelled, or the computer's clock is wrong). If another
    // request has already renewed it, use that one; otherwise renew it now. Try once more.
    const renewed = session && session.access !== current.access ? session : await refreshSession()
    if (!renewed) throw new ApiError(401, 'Session ended')
    response = await call(renewed.access)
    if (response.status === 401) {
      setSession(null)
      throw new ApiError(401, 'Session ended')
    }
  }
  if (!response.ok) throw await errorFromResponse(response)
  if (response.status === 204) return undefined as T
  if (responseType === 'blob') return (await response.blob()) as T
  return (await response.json()) as T
}

/** Only for tests: forget everything. */
export function resetAuthForTests() {
  session = null
  csrfToken = null
  refreshing = null
  listeners.clear()
}
