/** The login state shared by the login page and the dashboard (see AuthProvider.tsx). */
import { createContext, useContext } from 'react'

import type { SessionUser } from '@/lib/auth'

export type AuthState =
  | { status: 'checking' } // asking the server whether the refresh cookie is still valid
  | { status: 'signedIn'; user: SessionUser }
  /** ended = the session ran out or was cancelled (not a normal logout) */
  | { status: 'anonymous'; ended: boolean }
  | { status: 'error'; error: unknown } // e.g. offline while checking

export interface AuthContextValue {
  state: AuthState
  login: (phone: string, password: string) => Promise<void>
  logout: () => Promise<void>
  retry: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth() must be used inside <AuthProvider>')
  return value
}
