import { Languages } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation } from 'react-router'

import { ErrorBoundary } from '@/components/ErrorBoundary'
import { Logo } from '@/components/Logo'
import { Button } from '@/components/ui/button'
import { useLanguage } from '@/i18n'
import { cn } from '@/lib/utils'

/** Header + page + footer, shared by every public page. page replaces the routed page (Outlet). */
export function Layout({ page }: { page?: ReactNode } = {}) {
  const { t } = useTranslation()
  const { pathname } = useLocation()

  // A new page starts at the top, like a normal website.
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="sr-only z-[2000] rounded-md bg-card px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        {t('nav.skip')}
      </a>
      <Header />
      <main id="main" tabIndex={-1} className="container-page flex-1 py-6 outline-none sm:py-8">
        <ErrorBoundary resetKey={pathname}>
          {page ?? <Outlet />}
        </ErrorBoundary>
      </main>
      <Footer />
    </div>
  )
}

function Header() {
  const { t } = useTranslation()
  const { language, setLanguage } = useLanguage()
  const navClass = ({ isActive }: { isActive: boolean }) =>
    cn(
      'block rounded-md px-3 py-2 font-semibold whitespace-nowrap text-white no-underline hover:bg-white/15 hover:no-underline',
      isActive && 'bg-white/20 underline decoration-2 underline-offset-8',
    )

  return (
    <header className="bg-brand text-white shadow-md">
      <div className="container-page flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
        <Link to="/" className="flex items-center gap-2.5 text-white no-underline hover:no-underline">
          <Logo className="size-9 shrink-0" />
          <span className="flex flex-col leading-tight">
            <span className="text-lg font-bold">{t('app.name')}</span>
            <span className="text-xs text-white/85">{t('app.tagline')}</span>
          </span>
        </Link>
        {/* Phones: logo and language on the first row, the links on their own row below. */}
        <nav aria-label={t('nav.label')} className="order-3 w-full lg:order-2 lg:ml-auto lg:w-auto">
          <ul className="flex flex-wrap items-center gap-1">
            <li>
              <NavLink to="/" end className={navClass}>
                {t('nav.home')}
              </NavLink>
            </li>
            <li>
              <NavLink to="/map" className={navClass}>
                {t('nav.map')}
              </NavLink>
            </li>
            <li>
              <NavLink to="/safety" className={navClass}>
                {t('nav.safety')}
              </NavLink>
            </li>
            <li>
              <NavLink to="/contacts" className={navClass}>
                {t('nav.contacts')}
              </NavLink>
            </li>
          </ul>
        </nav>
        <Button
          variant="ghost"
          className="order-2 border border-white/60 text-white lg:order-3"
          aria-label={t('nav.switchLanguage')}
          onClick={() => setLanguage(language === 'en' ? 'ne' : 'en')}
        >
          <Languages aria-hidden="true" />
          <span lang={language === 'en' ? 'ne' : 'en'}>{t('nav.otherLanguage')}</span>
        </Button>
      </div>
    </header>
  )
}

function Footer() {
  const { t } = useTranslation()
  return (
    <footer className="mt-8 bg-slate-900 text-slate-100">
      <div className="container-page flex flex-col gap-2 py-6 text-sm">
        <p className="text-base font-semibold">{t('footer.complement')}</p>
        <p>{t('footer.prototype')}</p>
        <nav aria-label={t('nav.footerLabel')}>
          <ul className="flex flex-wrap gap-x-5 gap-y-1">
            <li>
              <Link to="/safety" className="text-sky-300">
                {t('nav.safety')}
              </Link>
            </li>
            <li>
              <Link to="/contacts" className="text-sky-300">
                {t('nav.contacts')}
              </Link>
            </li>
          </ul>
        </nav>
        <p>
          <Link to="/login" className="text-sky-300">
            {t('auth.staffLogin')}
          </Link>
        </p>
        <p className="text-slate-300">
          {t('footer.weather')}{' '}
          <a href="https://open-meteo.com/" className="text-sky-300" target="_blank" rel="noreferrer">
            Open-Meteo.com
          </a>{' '}
          (
          <a href="https://creativecommons.org/licenses/by/4.0/" className="text-sky-300" target="_blank" rel="noreferrer">
            CC BY 4.0 {t('footer.licence')}
          </a>
          ).
        </p>
      </div>
    </footer>
  )
}
