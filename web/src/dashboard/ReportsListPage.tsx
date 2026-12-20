import { Camera, FilterX, MapPin, MapPinOff } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'

import { DemoBadge } from '@/components/DemoBadge'
import { HazardLabel } from '@/components/HazardLabel'
import { EmptyState, LoadingRegion } from '@/components/States'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, Select } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { useLanguage } from '@/i18n'
import { formatDateTime, formatNumber } from '@/lib/format'
import { cn } from '@/lib/utils'

import { ApiErrorState } from './ApiErrorState'
import { useStaffReports, type ReportFilters } from './queries'
import { reportWardName } from './reportConfirmations'
import { ReportMap, reportsOffMap } from './ReportMap'
import { ReportStatusBadge } from './ReportStatusBadge'
import { TestRunBadge } from './TestRunBadge'
import type { StaffReport } from './types'
import { useStaffWards, useWardLabel } from './wards'

const STATUSES = ['SUBMITTED', 'UNDER_REVIEW', 'VERIFIED', 'REJECTED', 'DUPLICATE'] as const
const HAZARDS = ['FLOOD', 'LANDSLIDE', 'HEAVY_RAIN', 'ROAD_BLOCKED', 'OTHER'] as const
const FILTER_KEYS = ['status', 'hazard_type', 'ward', 'since', 'until'] as const
/** The ward filter's value for "outside the pilot area" (sent to the API as ?outside=true). */
const OUTSIDE = 'outside'

/** /dashboard/reports: citizen hazard reports, newest first, with filters (kept in the address,
 * so a filtered list can be shared) and a small map. New (SUBMITTED) reports are highlighted. */
export default function ReportsListPage() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const [params, setParams] = useSearchParams()
  const get = (key: string) => params.get(key) ?? undefined
  const ward = get('ward')
  const filters: ReportFilters = {
    status: get('status'),
    hazard_type: get('hazard_type'),
    ward: ward === OUTSIDE ? undefined : ward,
    outside: ward === OUTSIDE ? 'true' : undefined,
    since: get('since'),
    until: get('until'),
  }
  const reports = useStaffReports(filters)
  const wards = useStaffWards()
  const wardLabel = useWardLabel()

  function setFilter(key: (typeof FILTER_KEYS)[number], value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }
  const anyFilter = FILTER_KEYS.some((key) => params.get(key))

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.reports.title')} · ${t('dashboard.title')}`}</title>
      <div className="flex flex-col gap-1">
        <h1>{t('dashboard.reports.title')}</h1>
        <p className="text-muted-foreground">{t('dashboard.reports.intro')}</p>
      </div>

      <fieldset className="grid gap-3 rounded-lg border border-border bg-card p-4 sm:grid-cols-2 lg:grid-cols-[repeat(5,1fr)_auto] lg:items-end">
        <legend className="px-1 font-semibold">{t('dashboard.reports.filters')}</legend>
        <Field id="r-status" label={t('dashboard.reports.status')}>
          <Select id="r-status" value={filters.status ?? ''} onChange={(e) => setFilter('status', e.target.value)}>
            <option value="">{t('dashboard.reports.all')}</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>{t(`dashboard.reportStatus.${s}`)}</option>
            ))}
          </Select>
        </Field>
        <Field id="r-hazard" label={t('dashboard.reports.hazard')}>
          <Select id="r-hazard" value={filters.hazard_type ?? ''} onChange={(e) => setFilter('hazard_type', e.target.value)}>
            <option value="">{t('dashboard.reports.all')}</option>
            {HAZARDS.map((h) => (
              <option key={h} value={h}>{t(`hazard.${h}`)}</option>
            ))}
          </Select>
        </Field>
        <Field id="r-ward" label={t('dashboard.reports.ward')}>
          <Select id="r-ward" value={ward ?? ''} onChange={(e) => setFilter('ward', e.target.value)}>
            <option value="">{t('dashboard.reports.all')}</option>
            {wards.data?.features.map((w) => (
              <option key={w.id} value={w.id}>{wardLabel(w)}</option>
            ))}
            <option value={OUTSIDE}>{t('dashboard.reports.outside')}</option>
          </Select>
        </Field>
        <Field id="r-since" label={t('dashboard.reports.since')}>
          <Input id="r-since" type="date" value={filters.since ?? ''} onChange={(e) => setFilter('since', e.target.value)} />
        </Field>
        <Field id="r-until" label={t('dashboard.reports.until')}>
          <Input id="r-until" type="date" value={filters.until ?? ''} onChange={(e) => setFilter('until', e.target.value)} />
        </Field>
        <Button variant="outline" disabled={!anyFilter} onClick={() => setParams({}, { replace: true })}>
          <FilterX aria-hidden="true" />
          {t('dashboard.reports.clear')}
        </Button>
      </fieldset>

      {reports.isPending ? (
        <LoadingRegion className="grid gap-4 lg:grid-cols-[1fr_24rem]">
          <Skeleton className="h-64" />
          <Skeleton className="h-64" />
        </LoadingRegion>
      ) : reports.isError ? (
        <ApiErrorState error={reports.error} onRetry={() => void reports.refetch()} />
      ) : reports.data.length === 0 ? (
        <EmptyState>{t('dashboard.reports.none')}</EmptyState>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[1fr_24rem]">
          <section aria-live="polite" aria-busy={reports.isFetching} className="flex flex-col gap-2 lg:order-1">
            <p className="text-sm text-muted-foreground">
              {t('dashboard.reports.count', { count: reports.data.length, n: formatNumber(reports.data.length, language) })}
            </p>
            <ul className="flex flex-col gap-2" data-testid="report-rows">
              {reports.data.map((report) => (
                <ReportRow key={report.id} report={report} />
              ))}
            </ul>
          </section>
          <Card className="gap-3 lg:sticky lg:top-4 lg:order-2" data-testid="reports-map">
            <h2 className="text-lg">{t('dashboard.reports.mapTitle')}</h2>
            <div className="h-72 overflow-hidden rounded-md border border-border lg:h-96">
              <ReportMap reports={reports.data} wards={wards.data?.features ?? []} label={t('dashboard.reports.mapLabel')} className="size-full" />
            </div>
            <OffMapNote reports={reports.data} />
          </Card>
        </div>
      )}
    </div>
  )
}

function OffMapNote({ reports }: { reports: StaffReport[] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const wards = useStaffWards()
  const hidden = reportsOffMap(wards.data?.features ?? [], reports)
  if (hidden === 0) return null
  return <p className="text-sm text-muted-foreground">{t('dashboard.reports.mapHidden', { count: hidden, n: formatNumber(hidden, language) })}</p>
}

/** One report as a row (wide screens) or a card (phones). New reports are highlighted: they need review. */
function ReportRow({ report }: { report: StaffReport }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const isNew = report.status === 'SUBMITTED'

  return (
    <li
      data-testid="report-row"
      data-status={report.status}
      className={cn(
        'relative flex flex-col gap-2 rounded-lg border bg-card p-4 shadow-sm',
        isNew ? 'border-amber-500 border-l-8 bg-amber-50' : 'border-border',
        (report.status === 'REJECTED' || report.status === 'DUPLICATE') && 'opacity-80',
      )}
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold text-muted-foreground">#{report.id}</span>
        <ReportStatusBadge status={report.status} />
        {isNew && <span className="text-sm font-bold text-amber-900">{t('dashboard.reportStatus.needsReview')}</span>}
        <HazardLabel hazard={report.hazard_type} className="text-sm font-semibold" />
        {report.is_simulated && <DemoBadge />}
        {report.is_test_run && <TestRunBadge />}
      </div>
      <Link to={`/dashboard/reports/${report.id}`} className="line-clamp-2 font-semibold break-words text-foreground after:absolute after:inset-0">
        {report.description || t('dashboard.reportDetail.noDescription')}
      </Link>
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <span className={cn('inline-flex items-center gap-1', !report.in_pilot_area && 'font-semibold text-amber-900')}>
          {report.in_pilot_area ? <MapPin aria-hidden="true" className="size-4" /> : <MapPinOff aria-hidden="true" className="size-4" />}
          {reportWardName(report, language, t)}
        </span>
        <span className="inline-flex items-center gap-1">
          <Camera aria-hidden="true" className="size-4" />
          {report.photo_count
            ? t('dashboard.reports.photos', { count: report.photo_count, n: formatNumber(report.photo_count, language) })
            : t('dashboard.reports.noPhotos')}
        </span>
        <span>
          {t('dashboard.reports.seen')}: <time dateTime={report.observed_at}>{formatDateTime(report.observed_at, language)}</time>
        </span>
      </p>
    </li>
  )
}
