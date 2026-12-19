/**
 * Keeps the React pages in step with the login state in lib/auth.ts.
 *
 * On start it asks the server (once) whether the refresh cookie is still valid, so a page
 * reload keeps the person logged in. When the session ends for any reason, cached dashboard
 * data is removed from memory, so the next person on this computer cannot see it.
 */
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Outlet } from 'react-router'

import * as auth from '@/lib/auth'

import { AuthContext, type AuthContextValue, type AuthState } from './context'

function stateFor(session: auth.Session | null, ended = false): AuthState {
  return session ? { status: 'signedIn', user: session.user } : { status: 'anonymous', ended }
}

export function AuthProvider({ children }: { children?: ReactNode }) {
  const queryClient = useQueryClient()
  const existing = auth.getSession()
  const [state, setState] = useState<AuthState>(existing ? stateFor(existing) : { status: 'checking' })
  const loggingOut = useRef(false)

  const check = useCallback(() => {
    auth
      .refreshSession()
      .then((session) => setState(stateFor(session)))
      .catch((error: unknown) => setState({ status: 'error', error }))
  }, [])

  useEffect(() => {
    if (!auth.getSession()) check()
  }, [check])

  useEffect(
    () =>
      auth.onSessionChange((session) => {
        if (!session) queryClient.removeQueries({ queryKey: ['staff'] })
        setState((previous) => stateFor(session, previous.status === 'signedIn' && !loggingOut.current))
      }),
    [queryClient],
  )

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      login: async (phone, password) => {
        await auth.login(phone, password)
      },
      logout: async () => {
        loggingOut.current = true
        try {
          await auth.logout()
        } finally {
          loggingOut.current = false
        }
      },
      retry: () => {
        setState({ status: 'checking' })
        check()
      },
    }),
    [state, check],
  )

  return <AuthContext.Provider value={value}>{children ?? <Outlet />}</AuthContext.Provider>
}
