import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from './api'
import {
  apiRequest,
  canChangeAlerts,
  canReadDashboard,
  getSession,
  login,
  logout,
  needsRefresh,
  onSessionChange,
  refreshSession,
  resetAuthForTests,
  tokenExpiresAt,
} from './auth'

const USER = { id: 1, phone: '9800000099', full_name: 'Test', email: '', role: 'AUTHORITY', preferred_language: 'en', is_staff: false }

/** A fake JWT whose "exp" is `seconds` from now. Only the payload matters to the client. */
function token(seconds: number, id = 'a') {
  const payload = btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + seconds, jti: id }))
  return `header.${payload.replace(/=+$/, '')}.signature`
}

function json(status: number, body: unknown, headers: Record<string, string> = {}) {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  })
}

type Handler = (init: RequestInit) => Response | Promise<Response>

/** A fake server: routes[path] answers requests; calls records every request. */
function fakeServer(routes: Record<string, Handler>) {
  const calls: { path: string; init: RequestInit }[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const path = new URL(url).pathname
      calls.push({ path, init })
      const handler = routes[path]
      if (!handler) throw new Error(`unexpected request ${path}`)
      return handler(init)
    }),
  )
  return { calls, count: (path: string) => calls.filter((c) => c.path === path).length }
}

const csrf: Handler = () => json(200, { csrf_token: 'csrf-1' })
const header = (init: RequestInit, name: string) => new Headers(init.headers).get(name)

beforeEach(() => {
  resetAuthForTests()
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('tokens', () => {
  it('reads the expiry from the token', () => {
    const t = token(600)
    expect(tokenExpiresAt(t)! - Date.now()).toBeGreaterThan(590_000)
    expect(tokenExpiresAt('not-a-token')).toBeNull()
  })

  it('renews a token that expires within 30 seconds, or cannot be read', () => {
    expect(needsRefresh(token(600))).toBe(false)
    expect(needsRefresh(token(10))).toBe(true)
    expect(needsRefresh(token(-5))).toBe(true)
    expect(needsRefresh('garbage')).toBe(true)
  })

  it('knows which roles may use the dashboard', () => {
    expect(canReadDashboard('CITIZEN')).toBe(false)
    expect(canReadDashboard('COORDINATOR')).toBe(true)
    expect(canChangeAlerts('COORDINATOR')).toBe(false)
    expect(canChangeAlerts('AUTHORITY')).toBe(true)
    expect(canChangeAlerts('ADMIN')).toBe(true)
  })
})

describe('login', () => {
  it('sends the CSRF token and cookies, and keeps the access token in memory only', async () => {
    const access = token(900)
    const server = fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(200, { access, user: USER }),
    })

    await login('9800000099', 'pw')

    const call = server.calls.find((c) => c.path === '/api/auth/web/login/')!
    expect(header(call.init, 'X-CSRFToken')).toBe('csrf-1')
    expect(call.init.credentials).toBe('include')
    expect(getSession()?.access).toBe(access)
    expect(JSON.stringify({ ...localStorage })).not.toContain(access)
    expect(document.cookie).not.toContain(access)
  })

  it('wrong password: throws 401 and stays logged out', async () => {
    fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(401, { detail: 'No active account found with the given credentials' }),
    })
    await expect(login('9800000099', 'bad')).rejects.toMatchObject({ status: 401 })
    expect(getSession()).toBeNull()
  })

  it('rate limit: throws 429 with the seconds to wait', async () => {
    fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(429, { detail: 'Request was throttled. Expected available in 42 seconds.' }, { 'Retry-After': '42' }),
    })
    await expect(login('9800000099', 'pw')).rejects.toMatchObject({ status: 429, retryAfter: 42 })
  })

  it('rate limit: reads the seconds from the message if the header is hidden', async () => {
    fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(429, { detail: 'Request was throttled. Expected available in 7 seconds.' }),
    })
    await expect(login('9800000099', 'pw')).rejects.toMatchObject({ retryAfter: 7 })
  })

  it('gets a new CSRF token once if the server refuses the old one', async () => {
    let csrfCalls = 0
    const server = fakeServer({
      '/api/auth/web/csrf/': () => json(200, { csrf_token: `csrf-${++csrfCalls}` }),
      '/api/auth/web/login/': (init) =>
        header(init, 'X-CSRFToken') === 'csrf-2'
          ? json(200, { access: token(900), user: USER })
          : json(403, { detail: 'CSRF check failed: CSRF token incorrect.' }),
    })
    await login('9800000099', 'pw')
    expect(server.count('/api/auth/web/login/')).toBe(2)
    expect(getSession()).not.toBeNull()
  })
})

describe('silent refresh', () => {
  it('after a page reload, apiRequest first swaps the cookie for a token', async () => {
    const access = token(900)
    const server = fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/refresh/': () => json(200, { access, user: USER }),
      '/api/data/': (init) => json(200, { auth: header(init, 'Authorization') }),
    })

    const data = await apiRequest<{ auth: string }>('/api/data/')

    expect(data.auth).toBe(`Bearer ${access}`)
    expect(server.count('/api/auth/web/refresh/')).toBe(1)
  })

  it('renews a token that is about to expire before using it', async () => {
    const fresh = token(900, 'fresh')
    const server = fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(200, { access: token(5, 'old'), user: USER }),
      '/api/auth/web/refresh/': () => json(200, { access: fresh, user: USER }),
      '/api/data/': (init) => json(200, { auth: header(init, 'Authorization') }),
    })
    await login('9800000099', 'pw')

    const data = await apiRequest<{ auth: string }>('/api/data/')

    expect(data.auth).toBe(`Bearer ${fresh}`)
    expect(server.count('/api/data/')).toBe(1)
  })

  it('after a 401, renews once and repeats the request', async () => {
    const fresh = token(900, 'fresh')
    const server = fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(200, { access: token(900, 'revoked'), user: USER }),
      '/api/auth/web/refresh/': () => json(200, { access: fresh, user: USER }),
      '/api/data/': (init) => (header(init, 'Authorization') === `Bearer ${fresh}` ? json(200, { ok: true }) : json(401, {})),
    })
    await login('9800000099', 'pw')

    await expect(apiRequest('/api/data/')).resolves.toEqual({ ok: true })
    expect(server.count('/api/data/')).toBe(2)
  })

  it('many requests at once share ONE refresh (the cookie can only be used once)', async () => {
    let release!: () => void
    const gate = new Promise<void>((resolve) => (release = resolve))
    const server = fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/refresh/': async () => {
        await gate
        return json(200, { access: token(900), user: USER })
      },
      '/api/data/': () => json(200, { ok: true }),
    })

    const requests = Promise.all([apiRequest('/api/data/'), apiRequest('/api/data/'), refreshSession()])
    release()
    await requests

    expect(server.count('/api/auth/web/refresh/')).toBe(1)
    expect(server.count('/api/data/')).toBe(2)
  })
})

describe('logging out', () => {
  it('a failed refresh logs out cleanly and tells the app', async () => {
    fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(200, { access: token(5), user: USER }),
      '/api/auth/web/refresh/': () => json(401, { detail: 'Token is blacklisted' }),
    })
    await login('9800000099', 'pw')
    const changes: unknown[] = []
    onSessionChange((s) => changes.push(s))

    await expect(apiRequest('/api/data/')).rejects.toMatchObject({ status: 401 })

    expect(getSession()).toBeNull()
    expect(changes).toEqual([null])
  })

  it('a refused token that cannot be renewed ends the session', async () => {
    fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(200, { access: token(900), user: USER }),
      '/api/auth/web/refresh/': () => json(401, {}),
      '/api/data/': () => json(401, {}),
    })
    await login('9800000099', 'pw')

    await expect(apiRequest('/api/data/')).rejects.toBeInstanceOf(ApiError)
    expect(getSession()).toBeNull()
  })

  it('offline during refresh: throws status 0 but does NOT log out', async () => {
    fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(200, { access: token(5), user: USER }),
      '/api/auth/web/refresh/': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    await login('9800000099', 'pw')

    await expect(apiRequest('/api/data/')).rejects.toMatchObject({ status: 0 })
    expect(getSession()).not.toBeNull()
  })

  it('logout forgets the token at once and calls the server with the CSRF token', async () => {
    const server = fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/login/': () => json(200, { access: token(900), user: USER }),
      '/api/auth/web/logout/': () => new Response(null, { status: 204 }),
    })
    await login('9800000099', 'pw')

    await logout()

    expect(getSession()).toBeNull()
    const call = server.calls.find((c) => c.path === '/api/auth/web/logout/')!
    expect(header(call.init, 'X-CSRFToken')).toBe('csrf-1')
    expect(call.init.credentials).toBe('include')
  })
})

describe('API errors', () => {
  it('turns a 400 answer into field messages', async () => {
    fakeServer({
      '/api/auth/web/csrf/': csrf,
      '/api/auth/web/refresh/': () => json(200, { access: token(900), user: USER }),
      '/api/alerts/': () => json(400, { title_ne: ['This field may not be blank.'], source_url: ['Required.', 'Bad.'] }),
    })
    const error = (await apiRequest('/api/alerts/', { method: 'POST', body: {} }).catch((e: unknown) => e)) as ApiError
    expect(error.fieldErrors()).toEqual({ title_ne: 'This field may not be blank.', source_url: 'Required. Bad.' })
  })
})
