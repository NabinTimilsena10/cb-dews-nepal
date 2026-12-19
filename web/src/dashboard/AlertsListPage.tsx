import { Archive, FilePlus2, FilterX, Inbox } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'

import { useAuth } from '@/auth/context'
import { DemoBadge } from '@/components/DemoBadge'
import { HazardLabel } from '@/components/HazardLabel'
import { SeverityBadge } from '@/components/SeverityBadge'
import { EmptyState, LoadingRegion } from '@/components/States'
import { Button } from '@/components/ui/button'
import { Field, Select } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { canChangeAlerts } from '@/lib/auth'
import { formatDateTime, formatNumber } from '@/lib/format'
import { useWards } from '@/lib/queries'
import { useNow } from '@/lib/useNow'
import { cn } from '@/lib/utils'

import { ApiErrorState } from './ApiErrorState'
import { HAZARDS } from './alertForm'
import { useStaffAlerts, type AlertFilters, type AlertView } from './queries'
import { StatusBadge } from './StatusBadge'
import { TestRunBadge } from './TestRunBadge'
import type { StaffAlert } from './types'

const STATUSES = ['DRAFT', 'APPROVED', 'PUBLISHED', 'CANCELLED'] as const
/** Statuses an alert can have in each view: an open alert is never cancelled. */
const STATUSES_IN: Record<AlertView, readonly (typeof STATUSES)[number][]> = {
  open: ['DRAFT', 'APPROVED', 'PUBLISHED'],
  history: STATUSES,
}
const SOURCE_TYPES = ['OFFICIAL', 'ADMIN', 'AUTO_THRESHOLD', 'COMMUNITY', 'SIMULATED'] as const
const FILTER_KEYS = ['status', 'source_type', 'hazard', 'wards'] as const

/** Alerts, newest first: open ones by default, or the history (?view=history: cancelled and expired).
 * Filters live in the address (?status=DRAFT), so a filtered list can be shared. Nothing is ever deleted. */
export function AlertsListPage() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const { state } = useAuth()
  const [params, setParams] = useSearchParams()
  const view: AlertView = params.get('view') === 'history' ? 'history' : 'open'
  const filters: AlertFilters = {
    view,
    ...Object.fromEntries(FILTER_KEYS.map((key) => [key, params.get(key) ?? undefined])),
  }
  const alerts = useStaffAlerts(filters)
  const wards = useWards()
  const wardName = (id: number) => {
    const ward = wards.data?.features.find((w) => w.id === id)
    return ward ? localized(ward.properties, 'name', language) : `#${id}`
  }

  function setFilter(key: (typeof FILTER_KEYS)[number], value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  /** Switch Open/History and keep the filters, except a status the other view cannot have. */
  function viewLink(target: AlertView) {
    const next = new URLSearchParams(params)
    if (target === 'open') next.delete('view')
    else next.set('view', target)
    const status = next.get('status')
    if (status && !STATUSES_IN[target].includes(status as (typeof STATUSES)[number])) next.delete('status')
    return `?${next.toString()}`
  }

  const canCreate = state.status === 'signedIn' && canChangeAlerts(state.user.role)
  const anyFilter = FILTER_KEYS.some((key) => params.get(key))

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.alerts.title')} · ${t('dashboard.title')}`}</title>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1>{t('dashboard.alerts.title')}</h1>
          <p className="text-muted-foreground">{t('dashboard.alerts.intro')}</p>
        </div>
        {canCreate && (
          <Link
            to="/dashboard/alerts/new"
            className="inline-flex h-10 items-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground no-underline hover:bg-brand-dark hover:no-underline"
          >
            <FilePlus2 aria-hidden="true" className="size-4" />
            {t('dashboard.nav.newDraft')}
          </Link>
        )}
      </div>

      <nav aria-label={t('dashboard.alerts.views')} className="flex flex-col gap-2">
        <div className="inline-flex w-full rounded-lg border border-border bg-card p-1 sm:w-auto sm:self-start">
          {(['open', 'history'] as const).map((target) => {
            const Icon = target === 'open' ? Inbox : Archive
            return (
              <Link
                key={target}
                to={viewLink(target)}
                replace
                aria-current={view === target ? 'page' : undefined}
                data-testid={`view-${target}`}
                className={cn(
                  'inline-flex h-10 flex-1 items-center justify-center gap-2 rounded-md px-4 text-sm font-semibold no-underline hover:no-underline sm:flex-none',
                  view === target ? 'bg-primary text-primary-foreground' : 'text-foreground hover:bg-muted',
                )}
              >
                <Icon aria-hidden="true" className="size-4" />
                {t(`dashboard.alerts.${target}`)}
              </Link>
            )
          })}
        </div>
        <p className="text-sm text-muted-foreground">
          {t(view === 'open' ? 'dashboard.alerts.openHint' : 'dashboard.alerts.historyHint')}
        </p>
      </nav>

      <fieldset className="grid gap-3 rounded-lg border border-border bg-card p-4 sm:grid-cols-2 lg:grid-cols-[repeat(4,1fr)_auto] lg:items-end">
        <legend className="px-1 font-semibold">{t('dashboard.alerts.filters')}</legend>
        <Field id="f-status" label={t('dashboard.alerts.status')}>
          <Select id="f-status" value={filters.status ?? ''} onChange={(e) => setFilter('status', e.target.value)}>
            <option value="">{t('dashboard.alerts.all')}</option>
            {STATUSES_IN[view].map((s) => (
              <option key={s} value={s}>{t(`dashboard.status.${s}`)}</option>
            ))}
          </Select>
        </Field>
        <Field id="f-source" label={t('dashboard.alerts.sourceType')}>
          <Select id="f-source" value={filters.source_type ?? ''} onChange={(e) => setFilter('source_type', e.target.value)}>
            <option value="">{t('dashboard.alerts.all')}</option>
            {SOURCE_TYPES.map((s) => (
              <option key={s} value={s}>{t(`dashboard.form.sourceTypes.${s}`)}</option>
            ))}
          </Select>
        </Field>
        <Field id="f-hazard" label={t('dashboard.alerts.hazard')}>
          <Select id="f-hazard" value={filters.hazard ?? ''} onChange={(e) => setFilter('hazard', e.target.value)}>
            <option value="">{t('dashboard.alerts.all')}</option>
            {HAZARDS.map((h) => (
              <option key={h} value={h}>{t(`hazard.${h}`)}</option>
            ))}
          </Select>
        </Field>
        <Field id="f-ward" label={t('dashboard.alerts.ward')}>
          <Select id="f-ward" value={filters.wards ?? ''} onChange={(e) => setFilter('wards', e.target.value)}>
            <option value="">{t('dashboard.alerts.all')}</option>
            {wards.data?.features.map((w) => (
              <option key={w.id} value={w.id}>{localized(w.properties, 'name', language)}</option>
            ))}
          </Select>
        </Field>
        <Button
          variant="outline"
          disabled={!anyFilter}
          onClick={() => setParams(view === 'history' ? { view } : {}, { replace: true })}
        >
          <FilterX aria-hidden="true" />
          {t('dashboard.alerts.clear')}
        </Button>
      </fieldset>

      {alerts.isPending ? (
        <LoadingRegion className="flex flex-col gap-2">
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
        </LoadingRegion>
      ) : alerts.isError ? (
        <ApiErrorState error={alerts.error} onRetry={() => void alerts.refetch()} />
      ) : alerts.data.length === 0 ? (
        <EmptyState>{t(view === 'open' ? 'dashboard.alerts.noneOpen' : 'dashboard.alerts.noneHistory')}</EmptyState>
      ) : (
        <section aria-live="polite" aria-busy={alerts.isFetching} className="flex flex-col gap-2">
          <p className="text-sm text-muted-foreground">
            {t('dashboard.alerts.count', { count: alerts.data.length, n: formatNumber(alerts.data.length, language) })}
          </p>
          <ul className="flex flex-col gap-2" data-testid="alert-rows">
            {alerts.data.map((alert) => (
              <AlertRow key={alert.id} alert={alert} wardName={wardName} />
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

/** One alert as a row (wide screens) or a card (phones). Drafts are highlighted: they need a decision. */
function AlertRow({ alert, wardName }: { alert: StaffAlert; wardName: (id: number) => string }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const draft = alert.status === 'DRAFT'
  const now = useNow()
  const expired = new Date(alert.expires_at).getTime() <= now

  return (
    <li
      data-testid="alert-row"
      data-status={alert.status}
      className={cn(
        'relative grid gap-x-4 gap-y-2 rounded-lg border bg-card p-4 shadow-sm md:grid-cols-[4rem_1fr_auto] md:items-center',
        draft ? 'border-amber-500 border-l-8 bg-amber-50' : 'border-border',
        alert.status === 'CANCELLED' && 'opacity-80',
      )}
    >
      <span className="text-sm font-semibold text-muted-foreground">#{alert.id}</span>
      <div className="flex min-w-0 flex-col gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={alert.status} />
          {draft && !expired && <span className="text-sm font-bold text-amber-900">{t('dashboard.status.needsDecision')}</span>}
          {alert.is_active && <span className="text-sm font-semibold text-sev-low">{t('dashboard.status.active')}</span>}
          {expired && alert.status !== 'CANCELLED' && <span className="text-sm font-semibold text-muted-foreground">{t('dashboard.status.expired')}</span>}
          <SeverityBadge level={alert.severity} />
          <HazardLabel hazard={alert.hazard} className="text-sm font-semibold" />
          {alert.is_test_run && <TestRunBadge />}
          {alert.source_type === 'SIMULATED' ? (
            <DemoBadge />
          ) : (
            <span className="text-sm text-muted-foreground">{t(`dashboard.form.sourceTypes.${alert.source_type}`)}</span>
          )}
        </div>
        <Link to={`/dashboard/alerts/${alert.id}`} className="font-semibold text-foreground after:absolute after:inset-0">
          {localized(alert, 'title', language)}
        </Link>
        <p className="text-sm text-muted-foreground">{alert.wards.map(wardName).join(', ')}</p>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-2 text-sm text-muted-foreground md:text-right">
        <dt>{t('dashboard.alerts.created')}:</dt>
        <dd><time dateTime={alert.created_at}>{formatDateTime(alert.created_at, language)}</time></dd>
        <dt>{t('dashboard.alerts.expires')}:</dt>
        <dd><time dateTime={alert.expires_at}>{formatDateTime(alert.expires_at, language)}</time></dd>
      </dl>
    </li>
  )
}
