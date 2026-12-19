import { useTranslation } from 'react-i18next'
import { Navigate, useLocation } from 'react-router'

import { Layout } from '@/components/Layout'
import { ErrorState, LoadingRegion } from '@/components/States'
import { Skeleton } from '@/components/ui/skeleton'
import { DashboardLayout } from '@/dashboard/DashboardLayout'
import { NoAccessPage } from '@/dashboard/NoAccessPage'
import { canReadDashboard } from '@/lib/auth'

import { useAuth } from './context'

/**
 * The door to /dashboard: not logged in -> login page (and back here afterwards);
 * a citizen -> a clear "no access" page; COORDINATOR, AUTHORITY, ADMIN -> the dashboard.
 * The backend checks the role again on every request, so this is about clarity, not security.
 */
export function RequireStaff() {
  const { t } = useTranslation()
  const { state, retry } = useAuth()
  const location = useLocation()

  if (state.status === 'checking') {
    return (
      <LoadingRegion className="container-page flex flex-col gap-4 py-10">
        <span className="text-muted-foreground">{t('auth.checking')}</span>
        <Skeleton className="h-40" />
      </LoadingRegion>
    )
  }
  if (state.status === 'error') {
    return (
      <div className="container-page py-10">
        <ErrorState message={t('auth.checkFailed')} error={state.error} onRetry={retry} />
      </div>
    )
  }
  if (state.status === 'anonymous') {
    const next = encodeURIComponent(location.pathname + location.search)
    return <Navigate to={`/login?next=${next}${state.ended ? '&ended=1' : ''}`} replace />
  }
  if (!canReadDashboard(state.user.role)) {
    return <Layout page={<NoAccessPage user={state.user} />} />
  }
  return <DashboardLayout user={state.user} />
}
