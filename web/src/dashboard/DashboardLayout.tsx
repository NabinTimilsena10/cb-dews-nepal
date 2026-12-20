import { Activity, BellRing, CloudRain, ExternalLink, FilePlus2, House, Languages, LayoutDashboard, LogOut, MessageSquareText, MessageSquareWarning, ScrollText } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Outlet, useLocation } from 'react-router'

import { useAuth } from '@/auth/context'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import { Logo } from '@/components/Logo'
import { Button } from '@/components/ui/button'
import { useLanguage } from '@/i18n'
import { canChangeAlerts, type SessionUser } from '@/lib/auth'
import { cn } from '@/lib/utils'

/** Header with the staff member's name, a tab bar, and the page. Only for signed-in staff. */
export function DashboardLayout({ user }: { user: SessionUser }) {
  const { t } = useTranslation()
  const { pathname } = useLocation()
  const canChange = canChangeAlerts(user.role)

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  const isNew = pathname === '/dashboard/alerts/new'
  const tabs = [
    { to: '/dashboard', label: t('dashboard.nav.overview'), icon: LayoutDashboard, active: pathname === '/dashboard' },
    // "Alerts" stays highlighted on an alert's own pages, but not on "New draft".
    { to: '/dashboard/alerts', label: t('dashboard.nav.alerts'), icon: BellRing, active: pathname.startsWith('/dashboard/alerts') && !isNew },
    ...(canChange ? [{ to: '/dashboard/alerts/new', label: t('dashboard.nav.newDraft'), icon: FilePlus2, active: isNew }] : []),
    { to: '/dashboard/reports', label: t('dashboard.nav.reports'), icon: MessageSquareWarning, active: pathname.startsWith('/dashboard/reports') },
    { to: '/dashboard/rainfall', label: t('dashboard.nav.rainfall'), icon: CloudRain, active: pathname === '/dashboard/rainfall' },
    { to: '/dashboard/centres', label: t('dashboard.nav.centres'), icon: House, active: pathname === '/dashboard/centres' },
    // Phone numbers are personal data: only AUTHORITY and ADMIN see this page.
    ...(canChange
      ? [{ to: '/dashboard/sms-recipients', label: t('dashboard.nav.smsRecipients'), icon: MessageSquareText, active: pathname === '/dashboard/sms-recipients' }]
      : []),
    { to: '/dashboard/audit', label: t('dashboard.nav.audit'), icon: ScrollText, active: pathname === '/dashboard/audit' },
  ]

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="sr-only z-[2000] rounded-md bg-card px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        {t('nav.skip')}
      </a>
      <DashboardHeader user={user} />
      <nav aria-label={t('dashboard.nav.label')} className="border-b border-border bg-card shadow-sm">
        <ul className="container-page flex flex-wrap gap-1 py-1.5">
          {tabs.map(({ to, label, icon: Icon, active }) => (
            <li key={to} className="shrink-0">
              <Link
                to={to}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'flex items-center gap-2 rounded-md px-3 py-2 text-sm font-semibold text-foreground no-underline hover:bg-muted hover:no-underline',
                  active && 'bg-secondary text-secondary-foreground',
                )}
              >
                <Icon aria-hidden="true" className="size-4" />
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {!canChange && (
        <p className="border-b border-sky-200 bg-sky-50 text-sky-950">
          <span className="container-page block py-2 text-sm font-semibold">{t('dashboard.readOnly')}</span>
        </p>
      )}
      <main id="main" tabIndex={-1} className="container-page flex-1 py-6 outline-none sm:py-8">
        <ErrorBoundary resetKey={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
      <footer className="border-t border-border bg-card">
        <p className="container-page py-4 text-sm text-muted-foreground">{t('footer.complement')}</p>
      </footer>
    </div>
  )
}

function DashboardHeader({ user }: { user: SessionUser }) {
  const { t } = useTranslation()
  const { language, setLanguage } = useLanguage()
  const { logout } = useAuth()

  return (
    <header className="bg-brand-dark text-white shadow-md">
      <div className="container-page flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
        <Link to="/dashboard" className="flex items-center gap-2.5 text-white no-underline hover:no-underline">
          <Logo className="size-9 shrink-0" />
          <span className="flex flex-col leading-tight">
            <span className="text-lg font-bold">{t('app.name')}</span>
            <span className="flex items-center gap-1 text-xs text-white/85">
              <Activity aria-hidden="true" className="size-3.5" />
              {t('dashboard.title')}
            </span>
          </span>
        </Link>
        <div className="flex w-full flex-wrap items-center justify-between gap-2 sm:w-auto sm:justify-end">
          <p className="flex flex-col text-sm leading-tight" data-testid="signed-in-user">
            <span className="font-semibold">{user.full_name}</span>
            <span className="text-white/80">{t(`role.${user.role}`)}</span>
          </p>
          <div className="flex items-center gap-2">
            <Link
              to="/"
              className="hidden items-center gap-1 rounded-md px-2 py-2 text-sm font-semibold text-white md:inline-flex"
            >
              {t('dashboard.nav.publicSite')}
              <ExternalLink aria-hidden="true" className="size-3.5" />
            </Link>
            <Button
              variant="ghost"
              className="border border-white/60 text-white"
              aria-label={t('nav.switchLanguage')}
              onClick={() => setLanguage(language === 'en' ? 'ne' : 'en')}
            >
              <Languages aria-hidden="true" />
              <span lang={language === 'en' ? 'ne' : 'en'}>{t('nav.otherLanguage')}</span>
            </Button>
            <Button variant="ghost" className="border border-white/60 text-white" onClick={() => void logout()}>
              <LogOut aria-hidden="true" />
              {t('auth.logout')}
            </Button>
          </div>
        </div>
      </div>
    </header>
  )
}
