import { ArrowRight, CircleCheck, CircleX, Clock, FilePen, ListChecks, Megaphone, MessageSquareText, MessageSquareWarning, RefreshCw, Smartphone, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import type * as React from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { DemoBadge } from '@/components/DemoBadge'
import { HazardLabel } from '@/components/HazardLabel'
import { SeverityBadge } from '@/components/SeverityBadge'
import { EmptyState, LoadingRegion } from '@/components/States'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useLanguage } from '@/i18n'
import { formatDateTime, formatNumber, formatRelative, isOlderThan } from '@/lib/format'
import { riskByWard } from '@/lib/risk'
import type { RiskAssessment } from '@/lib/types'
import { cn } from '@/lib/utils'

import { ApiErrorState, useErrorText } from './ApiErrorState'
import { ConfirmDialog } from './ConfirmDialog'
import { acknowledgeConfirmation } from './confirmations'
import { useAcknowledgeRun, useOverview } from './queries'
import type { IngestionRun, IngestionStatus, Overview } from './types'
import { useStaffRisk, useStaffWards } from './wards'

export function OverviewPage() {
  const { t } = useTranslation()
  const overview = useOverview()

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.overview.title')} · ${t('dashboard.title')}`}</title>
      <h1>{t('dashboard.overview.title')}</h1>
      {overview.isPending ? (
        <LoadingRegion className="grid gap-4 md:grid-cols-3">
          <Skeleton className="h-32 md:col-span-3" />
        </LoadingRegion>
      ) : overview.isError ? (
        <ApiErrorState error={overview.error} onRetry={() => void overview.refetch()} />
      ) : (
        <>
          <AlertSummary alerts={overview.data.alerts} />
          <ReportSummary reports={overview.data.reports} />
        </>
      )}
      <RiskTable />
      {overview.data && (
        <div className="grid gap-6 lg:grid-cols-2">
          <DataHealth ingestion={overview.data.ingestion} />
          <PushStats push={overview.data.push_24h} />
          <SmsStats sms={overview.data.sms_24h} />
        </div>
      )}
    </div>
  )
}

function AlertSummary({ alerts }: { alerts: Overview['alerts'] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const n = (count: number) => ({ count, n: formatNumber(count, language) })
  const waiting = alerts.drafts_awaiting > 0

  return (
    <div className="grid gap-4 md:grid-cols-3">
      <Link
        to="/dashboard/alerts?status=DRAFT"
        data-testid="drafts-awaiting"
        className={cn(
          'flex flex-col gap-2 rounded-lg border-2 p-5 text-foreground no-underline shadow-sm hover:no-underline md:col-span-2',
          waiting ? 'border-amber-500 bg-amber-50 hover:bg-amber-100' : 'border-border bg-card hover:bg-muted',
        )}
      >
        <span className="flex items-center gap-3">
          <FilePen aria-hidden="true" className={cn('size-8 shrink-0', waiting ? 'text-amber-700' : 'text-muted-foreground')} />
          <span className="text-2xl font-bold">
            {waiting ? t('dashboard.overview.drafts', n(alerts.drafts_awaiting)) : t('dashboard.overview.noDrafts')}
          </span>
        </span>
        {alerts.drafts_expired > 0 && (
          <span className="text-sm text-amber-950">{t('dashboard.overview.draftsExpired', n(alerts.drafts_expired))}</span>
        )}
        <span className="inline-flex items-center gap-1 font-semibold text-brand">
          {t('dashboard.overview.reviewDrafts')}
          <ArrowRight aria-hidden="true" className="size-4" />
        </span>
      </Link>
      <Card className="gap-3">
        <Link to="/dashboard/alerts?status=APPROVED" className="flex items-center gap-2 font-semibold">
          <CircleCheck aria-hidden="true" className="size-5 text-sky-700" />
          {t('dashboard.overview.approved', n(alerts.approved_awaiting_publish))}
        </Link>
        <Link to="/dashboard/alerts?status=PUBLISHED" className="flex items-center gap-2 font-semibold">
          <Megaphone aria-hidden="true" className="size-5 text-brand" />
          {t('dashboard.overview.active', n(alerts.active))}
        </Link>
      </Card>
    </div>
  )
}

/** "New reports awaiting review": citizen reports nobody has looked at yet. */
function ReportSummary({ reports }: { reports: Overview['reports'] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const waiting = reports.submitted > 0
  return (
    <Link
      to="/dashboard/reports?status=SUBMITTED"
      data-testid="reports-awaiting"
      className={cn(
        'flex flex-col gap-2 rounded-lg border-2 p-5 text-foreground no-underline shadow-sm hover:no-underline',
        waiting ? 'border-amber-500 bg-amber-50 hover:bg-amber-100' : 'border-border bg-card hover:bg-muted',
      )}
    >
      <span className="flex items-center gap-3">
        <MessageSquareWarning aria-hidden="true" className={cn('size-8 shrink-0', waiting ? 'text-amber-700' : 'text-muted-foreground')} />
        <span className="text-2xl font-bold">
          {waiting
            ? t('dashboard.overview.reports', { count: reports.submitted, n: formatNumber(reports.submitted, language) })
            : t('dashboard.overview.noReports')}
        </span>
      </span>
      {reports.under_review > 0 && (
        <span className="text-sm">
          {t('dashboard.overview.reportsUnderReview', { count: reports.under_review, n: formatNumber(reports.under_review, language) })}
        </span>
      )}
      <span className="inline-flex items-center gap-1 font-semibold text-brand">
        {t('dashboard.overview.reviewReports')}
        <ArrowRight aria-hidden="true" className="size-4" />
      </span>
    </Link>
  )
}

function RiskTable() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const risk = useStaffRisk()
  const wards = useStaffWards()
  const byWard = riskByWard(risk.data?.results ?? [])
  const testWards = new Set(wards.data?.features.filter((w) => w.properties.is_test).map((w) => Number(w.id)))
  const name = (a: RiskAssessment) =>
    (language === 'ne' ? a.ward_name_ne : a.ward_name_en) + (testWards.has(a.ward) ? ` · ${t('dashboard.testWard')}` : '')

  return (
    <Card>
      <CardHeader>
        <h2>{t('dashboard.overview.riskTitle')}</h2>
        <p className="text-sm text-muted-foreground">{t('risk.intro')}</p>
      </CardHeader>
      {risk.isPending ? (
        <LoadingRegion>
          <Skeleton className="h-24" />
        </LoadingRegion>
      ) : risk.isError ? (
        <ApiErrorState error={risk.error} onRetry={() => void risk.refetch()} message={t('risk.loadError')} />
      ) : byWard.size === 0 ? (
        <EmptyState>{t('risk.emptyWards')}</EmptyState>
      ) : (
        <>
          {/* Phones: one small card per ward (a 4-column table does not fit). */}
          <ul className="flex flex-col gap-3 sm:hidden" data-testid="risk-cards">
            {[...byWard.entries()].map(([wardId, assessments]) => (
              <li key={wardId} className="flex flex-col gap-2 rounded-md border border-border p-3">
                <p className="font-semibold">{name(assessments[0])}</p>
                {(['FLOOD', 'LANDSLIDE'] as const).map((hazard) => {
                  const a = assessments.find((x) => x.hazard === hazard)
                  return (
                    <p key={hazard} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                      <HazardLabel hazard={hazard} />
                      <span className="flex flex-wrap items-center gap-1.5">
                        <SeverityBadge level={a?.level ?? 'UNKNOWN'} />
                        {a?.data_source === 'SIMULATED' && <DemoBadge />}
                      </span>
                    </p>
                  )
                })}
              </li>
            ))}
          </ul>
        <div className="hidden overflow-x-auto sm:block">
          <table className="w-full text-left text-sm" data-testid="risk-table">
            <thead className="border-b border-border text-muted-foreground">
              <tr>
                <th scope="col" className="py-2 pr-3 font-semibold">{t('dashboard.overview.ward')}</th>
                <th scope="col" className="py-2 pr-3 font-semibold"><HazardLabel hazard="FLOOD" /></th>
                <th scope="col" className="py-2 pr-3 font-semibold"><HazardLabel hazard="LANDSLIDE" /></th>
                <th scope="col" className="py-2 font-semibold">{t('dashboard.overview.assessed')}</th>
              </tr>
            </thead>
            <tbody>
              {[...byWard.entries()].map(([wardId, assessments]) => {
                const flood = assessments.find((a) => a.hazard === 'FLOOD')
                const landslide = assessments.find((a) => a.hazard === 'LANDSLIDE')
                const assessedAt = assessments.find((a) => a.assessed_at)?.assessed_at
                return (
                  <tr key={wardId} className="border-b border-border last:border-0">
                    <th scope="row" className="py-3 pr-3 font-semibold">{name(assessments[0])}</th>
                    {[flood, landslide].map((a, i) => (
                      <td key={i} className="py-3 pr-3">
                        <span className="flex flex-wrap items-center gap-1.5">
                          <SeverityBadge level={a?.level ?? 'UNKNOWN'} />
                          {a?.data_source === 'SIMULATED' && <DemoBadge />}
                        </span>
                      </td>
                    ))}
                    <td className="py-3 text-muted-foreground">
                      {assessedAt ? <time dateTime={assessedAt}>{formatRelative(assessedAt, language)}</time> : t('risk.notAssessed')}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        </>
      )}
    </Card>
  )
}

const RUN_STYLE: Record<IngestionStatus, { icon: typeof CircleCheck; className: string }> = {
  SUCCESS: { icon: CircleCheck, className: 'bg-sev-low text-sev-low-fg' },
  PARTIAL: { icon: TriangleAlert, className: 'bg-sev-moderate text-sev-moderate-fg' },
  FAILED: { icon: CircleX, className: 'bg-sev-critical text-sev-critical-fg' },
  RUNNING: { icon: RefreshCw, className: 'bg-sev-unknown text-sev-unknown-fg' },
}

function RunBadge({ status }: { status: IngestionStatus }) {
  const { t } = useTranslation()
  const { icon: Icon, className } = RUN_STYLE[status]
  return (
    <Badge className={className} data-run-status={status}>
      <Icon aria-hidden="true" />
      {t(`dashboard.ingestion.${status}`)}
    </Badge>
  )
}

function DataHealth({ ingestion }: { ingestion: Overview['ingestion'] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const { last_run: last, last_success_at: lastSuccess } = ingestion
  const failures = ingestion.open_failures_24h // reviewed problems no longer count
  const reviewed = ingestion.reviewed_failures_24h
  const [toAcknowledge, setToAcknowledge] = useState<IngestionRun | null>(null)
  const stale = !lastSuccess || isOlderThan(lastSuccess, 60)

  return (
    <Card data-testid="data-health">
      <CardHeader>
        <h2>{t('dashboard.overview.healthTitle')}</h2>
      </CardHeader>
      <dl className="grid grid-cols-[auto_1fr] items-start gap-x-4 gap-y-3 text-sm">
        <dt className="text-muted-foreground">{t('dashboard.overview.lastRun')}</dt>
        <dd className="flex flex-wrap items-center gap-2">
          {last ? (
            <>
              <RunBadge status={last.status} />
              {last.source === 'SIMULATED' && <DemoBadge />}
              <time dateTime={last.started_at} title={formatDateTime(last.started_at, language)}>
                {formatRelative(last.started_at, language)}
              </time>
              <span className="text-muted-foreground">
                {t('dashboard.overview.saved', { n: formatNumber(last.records_saved, language) })}
              </span>
            </>
          ) : (
            t('dashboard.overview.never')
          )}
        </dd>
        <dt className="text-muted-foreground">{t('dashboard.overview.lastSuccess')}</dt>
        <dd>{lastSuccess ? formatDateTime(lastSuccess, language) : t('dashboard.overview.never')}</dd>
        <dt className="text-muted-foreground">{t('dashboard.overview.runs24h')}</dt>
        <dd>{formatNumber(ingestion.runs_24h, language)}</dd>
        <dt className="text-muted-foreground">{t('dashboard.overview.failures24h')}</dt>
        <dd>
          <span data-testid="open-failures" className={cn('font-semibold', failures > 0 && 'text-destructive')}>
            {formatNumber(failures, language)}
          </span>
          {reviewed > 0 && (
            <span className="ml-2 text-muted-foreground">{t('dashboard.overview.plusReviewed', { n: formatNumber(reviewed, language) })}</span>
          )}
        </dd>
      </dl>
      {stale && (
        <p role="status" className="flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-950">
          <Clock aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {t('dashboard.overview.stale')}
        </p>
      )}
      <div className="flex flex-col gap-2">
        <h3 className="text-base">{t('dashboard.overview.recentFailures')}</h3>
        {ingestion.recent_failures.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t('dashboard.overview.noFailures')}</p>
        ) : (
          <ul className="flex flex-col gap-2 text-sm">
            {ingestion.recent_failures.map((run) => (
              <li key={run.id} className="rounded-md border border-border p-2" data-testid={`failure-${run.id}`}>
                <span className="flex flex-wrap items-center gap-2">
                  <RunBadge status={run.status} />
                  <time dateTime={run.started_at}>{formatDateTime(run.started_at, language)}</time>
                  {run.source === 'SIMULATED' && <DemoBadge />}
                  {ingestion.can_acknowledge && (
                    <Button variant="outline" size="sm" className="ml-auto" onClick={() => setToAcknowledge(run)}>
                      <ListChecks aria-hidden="true" />
                      {t('dashboard.acknowledge.action')}
                    </Button>
                  )}
                </span>
                <RunError run={run} />
              </li>
            ))}
          </ul>
        )}
      </div>
      {reviewed > 0 && <ReviewedProblems runs={ingestion.reviewed_failures} total={reviewed} />}
      {toAcknowledge && <AcknowledgeDialog run={toAcknowledge} onClose={() => setToAcknowledge(null)} />}
    </Card>
  )
}

/** The first line of the error and how many more points failed (one line per point); all of it on hover. */
function RunError({ run }: { run: IngestionRun }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  if (!run.error) return null
  const [first, ...more] = run.error.split('\n').filter(Boolean)
  return (
    <span className="mt-1 block break-words text-muted-foreground" title={run.error}>
      {first}
      {more.length > 0 && (
        <span className="font-semibold"> {t('dashboard.overview.morePoints', { count: more.length, n: formatNumber(more.length, language) })}</span>
      )}
    </span>
  )
}

/** Acknowledged failures: collapsed, still listed with who reviewed them, when, and the note. */
function ReviewedProblems({ runs, total }: { runs: IngestionRun[]; total: number }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  return (
    <details className="rounded-md border border-border p-2 text-sm" data-testid="reviewed-problems">
      <summary className="cursor-pointer font-semibold">
        {t('dashboard.overview.reviewedProblems', { n: formatNumber(total, language) })}
      </summary>
      <ul className="mt-2 flex flex-col gap-2">
        {runs.map((run) => (
          <li key={run.id} className="rounded-md bg-muted p-2" data-testid={`reviewed-${run.id}`}>
            <span className="flex flex-wrap items-center gap-2">
              <RunBadge status={run.status} />
              <time dateTime={run.started_at}>{formatDateTime(run.started_at, language)}</time>
              {run.source === 'SIMULATED' && <DemoBadge />}
            </span>
            <RunError run={run} />
            <span className="mt-1 flex items-start gap-1.5">
              <CircleCheck aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-sev-low" />
              <span>
                {t('dashboard.overview.reviewedBy', {
                  name: run.acknowledged_by ?? t('dashboard.overview.removedAccount'),
                  time: run.acknowledged_at ? formatDateTime(run.acknowledged_at, language) : '',
                })}
                {run.acknowledgement_note && <span className="block italic">“{run.acknowledgement_note}”</span>}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </details>
  )
}

function AcknowledgeDialog({ run, onClose }: { run: IngestionRun; onClose: () => void }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const acknowledge = useAcknowledgeRun()
  const errorText = useErrorText()
  return (
    <ConfirmDialog
      confirmation={acknowledgeConfirmation(run, language, t)}
      busy={acknowledge.isPending}
      error={acknowledge.isError ? errorText(acknowledge.error, t('dashboard.actions.failed')) : null}
      onConfirm={(note) => acknowledge.mutate({ id: run.id, note }, { onSuccess: onClose })}
      onClose={onClose}
    />
  )
}

function PushStats({ push }: { push: Overview['push_24h'] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const tiles: [string, number, React.ReactNode, string][] = [
    ['sent', push.sent, <CircleCheck key="i" aria-hidden="true" className="size-5 text-sev-low" />, ''],
    ['failed', push.failed, <CircleX key="i" aria-hidden="true" className="size-5 text-sev-critical" />, push.failed > 0 ? 'text-destructive' : ''],
    ['queued', push.queued, <Clock key="i" aria-hidden="true" className="size-5 text-muted-foreground" />, ''],
  ]
  return (
    <Card data-testid="push-stats">
      <CardHeader>
        <h2>{t('dashboard.overview.pushTitle')}</h2>
      </CardHeader>
      <dl className="grid grid-cols-3 gap-3">
        {tiles.map(([key, value, icon, tone]) => (
          <div key={key} className="flex flex-col gap-1 rounded-md bg-muted p-3">
            <dt className="flex items-center gap-1.5 text-sm text-muted-foreground">
              {icon}
              {t(`dashboard.overview.${key as 'sent' | 'failed' | 'queued'}`)}
            </dt>
            <dd className={cn('text-3xl font-bold', tone)}>{formatNumber(value, language)}</dd>
          </div>
        ))}
      </dl>
      <p className="flex items-center gap-2 text-sm">
        <Smartphone aria-hidden="true" className="size-4 text-muted-foreground" />
        {t('dashboard.overview.devices')}: <strong>{formatNumber(push.active_devices, language)}</strong>
      </p>
      <p className="text-sm text-muted-foreground">{t('dashboard.overview.pushNote')}</p>
    </Card>
  )
}

function SmsStats({ sms }: { sms: Overview['sms_24h'] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const n = (value: number) => formatNumber(value, language)
  const tiles: [string, number, React.ReactNode, string][] = [
    ['sent', sms.sent, <CircleCheck key="i" aria-hidden="true" className="size-5 text-sev-low" />, ''],
    ['failed', sms.failed, <CircleX key="i" aria-hidden="true" className="size-5 text-sev-critical" />, sms.failed > 0 ? 'text-destructive' : ''],
    ['queued', sms.queued, <Clock key="i" aria-hidden="true" className="size-5 text-muted-foreground" />, ''],
  ]
  return (
    <Card data-testid="sms-stats">
      <CardHeader>
        <h2>{t('dashboard.overview.smsTitle')}</h2>
      </CardHeader>
      <dl className="grid grid-cols-3 gap-3">
        {tiles.map(([key, value, icon, tone]) => (
          <div key={key} className="flex flex-col gap-1 rounded-md bg-muted p-3">
            <dt className="flex items-center gap-1.5 text-sm text-muted-foreground">
              {icon}
              {t(`dashboard.overview.${key as 'sent' | 'failed' | 'queued'}`)}
            </dt>
            <dd className={cn('text-3xl font-bold', tone)}>{n(value)}</dd>
          </div>
        ))}
      </dl>
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
        <span className="flex items-center gap-2">
          <MessageSquareText aria-hidden="true" className="size-4 text-muted-foreground" />
          {t('dashboard.overview.smsRecipients')}: <strong>{n(sms.active_recipients)}</strong>
          {sms.active_test_recipients > 0 && (
            <span className="text-muted-foreground">({t('dashboard.overview.smsTestRecipients', { n: n(sms.active_test_recipients) })})</span>
          )}
        </span>
        <span>
          {t('dashboard.overview.smsParts')}: <strong>{n(sms.parts_sent)}</strong>
        </span>
      </p>
      <p className={cn('text-sm', sms.provider === 'console' ? 'font-semibold text-foreground' : 'text-muted-foreground')}>
        {sms.provider === 'console' ? t('dashboard.overview.smsConsole') : t('dashboard.overview.smsNote', { provider: sms.provider })}
      </p>
    </Card>
  )
}
