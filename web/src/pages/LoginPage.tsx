import { LogIn, ShieldCheck, TimerReset } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useSearchParams } from 'react-router'

import { useAuth } from '@/auth/context'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { describedBy, Field, Input } from '@/components/ui/input'
import { useLanguage } from '@/i18n'
import { ApiError } from '@/lib/api'
import { formatNumber } from '@/lib/format'

/** Only paths inside the dashboard, so a link cannot send people to another website. */
function safeNext(next: string | null): string {
  return next && next.startsWith('/dashboard') ? next : '/dashboard'
}

/** Staff login. Citizens who log in are let in here, then told the dashboard is not for them. */
export function LoginPage() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const { state, login } = useAuth()
  const [params] = useSearchParams()
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [secondsLeft, startCountdown] = useCountdown()

  if (state.status === 'signedIn') return <Navigate to={safeNext(params.get('next'))} replace />

  const ended = (state.status === 'anonymous' && state.ended) || params.get('ended') === '1'

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (!phone.trim() || !password) {
      setError(t('auth.missing'))
      return
    }
    setBusy(true)
    try {
      await login(phone.trim(), password)
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 429) {
        startCountdown(caught.retryAfter ?? 60)
      } else if (caught instanceof ApiError && (caught.status === 401 || caught.status === 400)) {
        setError(t('auth.wrong'))
      } else if (caught instanceof ApiError && caught.status === 0) {
        setError(t('common.offline'))
      } else {
        setError(t('auth.failed'))
      }
    } finally {
      setBusy(false)
    }
  }

  const limited = secondsLeft > 0
  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-6">
      <title>{`${t('auth.title')} · ${t('app.name')}`}</title>
      <div className="flex flex-col gap-2">
        <h1 className="flex items-center gap-2">
          <ShieldCheck aria-hidden="true" className="size-7 text-brand" />
          {t('auth.title')}
        </h1>
        <p className="text-muted-foreground">{t('auth.intro')}</p>
      </div>

      {ended && (
        <p role="status" className="rounded-lg border border-amber-300 bg-amber-50 p-3 font-semibold text-amber-950">
          {t('auth.ended')}
        </p>
      )}

      <Card>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          <Field id="phone" label={t('auth.phone')}>
            <Input
              id="phone"
              type="tel"
              inputMode="tel"
              autoComplete="username"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              {...describedBy('phone', false)}
            />
          </Field>
          <Field id="password" label={t('auth.password')}>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>

          {limited && (
            <p role="alert" className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-950">
              <TimerReset aria-hidden="true" className="mt-0.5 size-5 shrink-0" />
              <span>
                <span className="block font-semibold">{t('auth.rateLimited')}</span>
                {t('auth.waitSeconds', { count: secondsLeft, n: formatNumber(secondsLeft, language) })}
              </span>
            </p>
          )}
          {error && !limited && (
            <p role="alert" className="rounded-lg border border-destructive/40 bg-red-50 p-3 font-semibold text-destructive">
              {error}
            </p>
          )}

          <Button type="submit" size="lg" disabled={busy || limited || state.status === 'checking'}>
            <LogIn aria-hidden="true" />
            {busy ? t('auth.signingIn') : t('auth.submit')}
          </Button>
        </form>
      </Card>
      <p className="text-sm text-muted-foreground" data-testid="session-rule">{t('auth.sessionRule')}</p>
      <p className="text-sm text-muted-foreground">{t('auth.citizenNote')}</p>
    </div>
  )
}

/** [seconds left, start(seconds)]: counts down once a second to 0. */
function useCountdown(): [number, (seconds: number) => void] {
  const [left, setLeft] = useState(0)
  const running = left > 0
  useEffect(() => {
    if (!running) return
    const timer = window.setInterval(() => setLeft((n) => Math.max(0, n - 1)), 1000)
    return () => window.clearInterval(timer)
  }, [running])
  return [left, setLeft]
}
