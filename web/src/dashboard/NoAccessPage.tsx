import { Home, LogOut, ShieldX } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { useAuth } from '@/auth/context'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import type { SessionUser } from '@/lib/auth'

/** Shown to a logged-in citizen who opens /dashboard. */
export function NoAccessPage({ user }: { user: SessionUser }) {
  const { t } = useTranslation()
  const { logout } = useAuth()
  return (
    <Card className="mx-auto max-w-xl border-l-8 border-l-sev-unknown" data-testid="no-access">
      <title>{`${t('auth.noAccessTitle')} · ${t('app.name')}`}</title>
      <h1 className="flex items-center gap-2">
        <ShieldX aria-hidden="true" className="size-7 shrink-0 text-sev-unknown" />
        {t('auth.noAccessTitle')}
      </h1>
      <p>{t('auth.noAccessText', { name: user.full_name, role: t(`role.${user.role}`) })}</p>
      <p className="text-muted-foreground">{t('auth.noAccessHelp')}</p>
      <div className="flex flex-wrap gap-2">
        <Link to="/" className="inline-flex h-10 items-center gap-2 rounded-md bg-primary px-4 font-semibold text-primary-foreground no-underline hover:bg-brand-dark hover:no-underline">
          <Home aria-hidden="true" className="size-4" />
          {t('auth.backHome')}
        </Link>
        <Button variant="outline" onClick={() => void logout()}>
          <LogOut aria-hidden="true" />
          {t('auth.logout')}
        </Button>
      </div>
    </Card>
  )
}
