import { ArrowLeft, Ban, CircleCheck, ExternalLink, Megaphone, MessageSquareText, Pencil, Radar, Send, Smartphone } from 'lucide-react'
import { useState } from 'react'
import type * as React from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useParams } from 'react-router'

import { DemoBadge } from '@/components/DemoBadge'
import { HazardLabel } from '@/components/HazardLabel'
import { SeverityBadge } from '@/components/SeverityBadge'
import { SourceBadge } from '@/components/SourceBadge'
import { LoadingRegion } from '@/components/States'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { formatDateTime, formatNumber } from '@/lib/format'
import { useNow } from '@/lib/useNow'

import { ApiErrorState, useErrorText } from './ApiErrorState'
import { ConfirmDialog } from './ConfirmDialog'
import { confirmationFor } from './confirmations'
import { useAlertAction, useAlertReview } from './queries'
import { StatusBadge } from './StatusBadge'
import { TestRunBadge } from './TestRunBadge'
import type { AlertReview, StatusAction, WhyAssessment } from './types'

export function AlertReviewPage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const review = useAlertReview(id)

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.review.title', { id })} · ${t('dashboard.title')}`}</title>
      <Link to="/dashboard/alerts" className="inline-flex items-center gap-1 self-start font-semibold">
        <ArrowLeft aria-hidden="true" className="size-4" />
        {t('dashboard.review.back')}
      </Link>
      {review.isPending ? (
        <LoadingRegion className="flex flex-col gap-4">
          <Skeleton className="h-24" />
          <Skeleton className="h-64" />
        </LoadingRegion>
      ) : review.isError ? (
        <ApiErrorState error={review.error} onRetry={() => void review.refetch()} />
      ) : (
        <ReviewContent review={review.data} />
      )}
    </div>
  )
}

function ReviewContent({ review }: { review: AlertReview }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const { alert } = review
  const saved = (useLocation().state as { saved?: boolean } | null)?.saved
  const now = useNow()
  const expired = new Date(alert.expires_at).getTime() <= now

  return (
    <>
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-muted-foreground">#{alert.id}</span>
          <StatusBadge status={alert.status} />
          <SeverityBadge level={alert.severity} />
          <HazardLabel hazard={alert.hazard} className="font-semibold" />
          {alert.is_test_run && <TestRunBadge />}
        </div>
        <h1 className="break-words">{localized(alert, 'title', language)}</h1>
        <SourceBadge sourceType={alert.source_type} sourceName={alert.source_name} />
      </header>

      {saved && (
        <p role="status" className="rounded-md border border-green-300 bg-green-50 p-3 font-semibold text-green-900">
          {t('dashboard.review.saved')}
        </p>
      )}
      <Actions review={review} expired={expired} />

      <section aria-labelledby="content-title" className="flex flex-col gap-3">
        <h2 id="content-title" className="sr-only">{t('dashboard.review.content')}</h2>
        <div className="grid gap-4 lg:grid-cols-2">
          {(['en', 'ne'] as const).map((lang) => (
            <Card key={lang} lang={lang} data-testid={`content-${lang}`}>
              <CardHeader>
                <p className="text-sm font-bold tracking-wide text-muted-foreground uppercase">
                  {lang === 'en' ? 'English' : 'नेपाली'}
                </p>
                <h3 className="text-xl break-words">{alert[`title_${lang}`]}</h3>
              </CardHeader>
              <div className="flex flex-col gap-1">
                <h4 className="text-sm font-semibold text-muted-foreground">{t('dashboard.review.message')}</h4>
                <p className="whitespace-pre-line">{alert[`message_${lang}`]}</p>
              </div>
              <div className="flex flex-col gap-1">
                <h4 className="text-sm font-semibold text-muted-foreground">{t('dashboard.review.instructions')}</h4>
                <p className="whitespace-pre-line">{alert[`instructions_${lang}`]}</p>
              </div>
            </Card>
          ))}
        </div>
      </section>

      {review.risk_assessments.length > 0 && <WhySection assessments={review.risk_assessments} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <Details review={review} />
        <Deliveries review={review} />
      </div>
    </>
  )
}

/** The buttons the backend says are allowed now, each behind a confirmation dialog. */
function Actions({ review, expired }: { review: AlertReview; expired: boolean }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const errorText = useErrorText()
  const { alert, allowed_actions: allowed } = review
  const action = useAlertAction(alert.id)
  const [open, setOpen] = useState<StatusAction | null>(null)
  const [done, setDone] = useState<StatusAction | null>(null)

  const buttons: { key: StatusAction; icon: typeof Send; variant: 'default' | 'outline' }[] = [
    { key: 'approve', icon: CircleCheck, variant: 'default' },
    { key: 'publish', icon: Megaphone, variant: 'default' },
    { key: 'cancel', icon: Ban, variant: 'outline' },
  ]
  const visible = buttons.filter((b) => allowed.includes(b.key))

  return (
    <section aria-label={t('dashboard.review.actions')} className="flex flex-col gap-3">
      {expired && alert.status !== 'CANCELLED' && alert.status !== 'PUBLISHED' && (
        <p role="status" className="rounded-md border border-amber-300 bg-amber-50 p-3 font-semibold text-amber-950">
          {t('dashboard.review.expiredWarning')}
        </p>
      )}
      {done && (
        <p role="status" className="rounded-md border border-green-300 bg-green-50 p-3 font-semibold text-green-900" data-testid="action-done">
          {t(`dashboard.actions.done.${done}`)}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {allowed.includes('edit') && (
          <Link
            to={`/dashboard/alerts/${alert.id}/edit`}
            className="inline-flex h-10 items-center gap-2 rounded-md border border-border bg-card px-4 text-sm font-semibold text-foreground no-underline hover:bg-muted hover:no-underline"
          >
            <Pencil aria-hidden="true" className="size-4" />
            {t('dashboard.actions.edit')}
          </Link>
        )}
        {visible.map(({ key, icon: Icon, variant }) => (
          <Button
            key={key}
            variant={variant}
            className={key === 'cancel' ? 'border-destructive text-destructive hover:bg-red-50' : undefined}
            onClick={() => {
              action.reset()
              setDone(null)
              setOpen(key)
            }}
          >
            <Icon aria-hidden="true" />
            {t(`dashboard.actions.${key}`)}
          </Button>
        ))}
        {allowed.length === 0 && <p className="text-muted-foreground">{t('dashboard.review.noActions')}</p>}
      </div>
      {open && (
        <ConfirmDialog
          confirmation={confirmationFor(open, review, language, t)}
          busy={action.isPending}
          error={action.isError ? errorText(action.error, t('dashboard.actions.failed')) : null}
          onClose={() => setOpen(null)}
          onConfirm={(reason) =>
            action.mutate(
              { action: open, reason },
              {
                onSuccess: () => {
                  setDone(open)
                  setOpen(null)
                },
              },
            )
          }
        />
      )}
    </section>
  )
}

/** Why the threshold engine made this draft: the numbers, the thresholds and the data source. */
function WhySection({ assessments }: { assessments: WhyAssessment[] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const mm = (value: number | null | undefined) => (value === null || value === undefined ? '–' : `${formatNumber(value, language)} mm`)

  return (
    <Card className="border-l-8 border-l-brand" data-testid="why-section">
      <CardHeader>
        <h2 className="flex items-center gap-2">
          <Radar aria-hidden="true" className="size-6 text-brand" />
          {t('dashboard.review.whyTitle')}
        </h2>
        <p className="text-muted-foreground">{t('dashboard.review.whyIntro')}</p>
      </CardHeader>
      {assessments.map((a) => (
        <div key={a.id} className="flex flex-col gap-3 border-t border-border pt-4">
          <div className="flex flex-wrap items-center gap-2">
            <strong>{localized(a, 'ward_name', language)}</strong>
            <HazardLabel hazard={a.hazard} className="font-semibold" />
            <SeverityBadge level={a.level} />
            {a.data_source === 'SIMULATED' && <DemoBadge />}
          </div>
          <p className="text-sm text-muted-foreground">
            {t('dashboard.review.dataSource')}: <strong className="text-foreground">{t(`dataSource.${a.data_source}`)}</strong>
            {' · '}
            {t('dashboard.review.assessedAt', { time: formatDateTime(a.assessed_at, language) })}
            {a.data_until && ` · ${t('dashboard.review.dataUntil', { time: formatDateTime(a.data_until, language) })}`}
          </p>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm [&_td]:pr-2 [&_th]:pr-2">
              <caption className="pb-2 text-left font-semibold">{t('dashboard.review.crossed')}</caption>
              <thead className="border-b border-border text-muted-foreground">
                <tr>
                  <th scope="col" className="py-2 pr-3">{t('dashboard.review.metric')}</th>
                  <th scope="col" className="py-2 pr-3">{t('dashboard.review.measured')}</th>
                  <th scope="col" className="py-2 pr-3">{t('dashboard.review.threshold')}</th>
                  <th scope="col" className="hidden py-2 sm:table-cell">{t('dashboard.review.level')}</th>
                </tr>
              </thead>
              <tbody>
                {a.triggered_by.map((rule) => (
                  <tr key={`${rule.metric}-${rule.threshold}`} className="border-b border-border last:border-0">
                    <th scope="row" className="py-2 pr-3 font-semibold">{t(`metric.${rule.metric as 'RAIN_1H'}`)}</th>
                    <td className="py-2 pr-3 text-base font-bold">
                      {mm(rule.value)}
                      {/* On phones the Level column is hidden and the badge sits here instead. */}
                      <span className="mt-1 block sm:hidden"><SeverityBadge level={rule.level} /></span>
                    </td>
                    <td className="py-2 pr-3">≥ {mm(rule.threshold)}</td>
                    <td className="hidden py-2 sm:table-cell"><SeverityBadge level={rule.level} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {a.thresholds.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm [&_td]:pr-2 [&_th]:pr-2 [&_td:not(:last-child)]:whitespace-nowrap">
                <caption className="pb-2 text-left font-semibold">{t('dashboard.review.thresholdTable')}</caption>
                <thead className="border-b border-border text-muted-foreground">
                  <tr>
                    <th scope="col" className="py-2 pr-3">{t('dashboard.review.metric')}</th>
                    <th scope="col" className="py-2 pr-3">{t('level.MODERATE')}</th>
                    <th scope="col" className="py-2 pr-3">{t('level.HIGH')}</th>
                    <th scope="col" className="py-2 pr-3">{t('level.CRITICAL')}</th>
                    <th scope="col" className="py-2">{t('dashboard.review.appliesTo')}</th>
                  </tr>
                </thead>
                <tbody>
                  {a.thresholds.map((th) => (
                    <tr key={th.id} className="border-b border-border last:border-0">
                      <th scope="row" className="py-2 pr-3 font-semibold">{t(`metric.${th.metric as 'RAIN_1H'}`)}</th>
                      <td className="py-2 pr-3">{mm(th.moderate_mm)}</td>
                      <td className="py-2 pr-3">{mm(th.high_mm)}</td>
                      <td className="py-2 pr-3">{mm(th.critical_mm)}</td>
                      <td className="py-2">{th.ward === null ? t('dashboard.review.allWards') : localized(a, 'ward_name', language)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <details className="text-sm">
            <summary className="cursor-pointer font-semibold text-brand">{t('dashboard.review.allMetrics')}</summary>
            <dl className="mt-2 grid gap-x-4 gap-y-1 sm:grid-cols-2">
              {Object.entries(a.metrics).flatMap(([source, values]) =>
                Object.entries(values).map(([metric, value]) => (
                  <div key={`${source}-${metric}`} className="flex justify-between gap-2 border-b border-border py-1">
                    <dt>
                      {t(`metric.${metric as 'RAIN_1H'}`)}{' '}
                      <span className="text-muted-foreground">({t(`dataSource.${source as 'MODELLED'}`)})</span>
                    </dt>
                    <dd className="font-semibold">{mm(value)}</dd>
                  </div>
                )),
              )}
            </dl>
          </details>
        </div>
      ))}
    </Card>
  )
}

function Details({ review }: { review: AlertReview }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const { alert } = review
  const when = (iso: string | null) => (iso ? formatDateTime(iso, language) : '–')
  const who = (p: AlertReview['created_by']) => (p ? `${p.full_name} (${t(`role.${p.role as 'ADMIN'}`)})` : t('dashboard.review.system'))

  const rows: [string, React.ReactNode][] = [
    [t('dashboard.review.wards'), review.wards.map((w) => localized(w, 'name', language)).join(', ')],
    [t('dashboard.review.expires'), when(alert.expires_at)],
    [t('dashboard.review.createdBy'), `${who(review.created_by)}, ${when(alert.created_at)}`],
  ]
  if (alert.approved_at) rows.push([t('dashboard.review.approvedBy'), `${who(review.approved_by)}, ${when(alert.approved_at)}`])
  if (alert.published_at) rows.push([t('dashboard.review.publishedAt'), when(alert.published_at)])
  if (alert.source_url)
    rows.push([
      t('dashboard.review.sourceLink'),
      <a key="url" href={alert.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 break-all">
        {alert.source_url}
        <ExternalLink aria-hidden="true" className="size-3.5 shrink-0" />
      </a>,
    ])
  if (alert.supersedes)
    rows.push([t('dashboard.review.supersedes'), <Link key="s" to={`/dashboard/alerts/${alert.supersedes}`}>#{alert.supersedes}</Link>])
  if (review.superseded_by.length)
    rows.push([
      t('dashboard.review.supersededBy'),
      <span key="sb" className="flex gap-2">
        {review.superseded_by.map((id) => (
          <Link key={id} to={`/dashboard/alerts/${id}`}>#{id}</Link>
        ))}
      </span>,
    ])
  if (review.source_reports.length)
    rows.push([
      t('dashboard.review.fromReport'),
      <span key="r" className="flex flex-wrap gap-2" data-testid="source-reports">
        {review.source_reports.map((r) => (
          <Link key={r.id} to={`/dashboard/reports/${r.id}`}>#{r.id}</Link>
        ))}
      </span>,
    ])
  if (alert.cancelled_reason) rows.push([t('dashboard.review.cancelledReason'), alert.cancelled_reason])

  return (
    <Card>
      <CardHeader>
        <h2>{t('dashboard.review.details')}</h2>
      </CardHeader>
      <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
        {rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="font-semibold text-muted-foreground">{label}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}

function Deliveries({ review }: { review: AlertReview }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const n = (value: number) => formatNumber(value, language)
  const { total } = review.target_devices
  const sms = review.target_sms
  const sentAnything = (['PUSH', 'SMS'] as const).some((c) => Object.values(review.deliveries[c]).some((v) => v > 0))

  return (
    <Card data-testid="deliveries">
      <CardHeader>
        <h2>{t('dashboard.review.deliveriesTitle')}</h2>
      </CardHeader>
      <p className="flex items-start gap-2 text-sm">
        <Smartphone aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
        <span>
          {total > 0 ? t('dashboard.review.reach', { count: total, n: n(total) }) : t('dashboard.review.reachNone')}
          {review.target_devices.by_ward.length > 1 && (
            <span className="block text-muted-foreground">
              {review.target_devices.by_ward.map((w) => `${localized(w, 'name', language)}: ${n(w.devices)}`).join(' · ')}
            </span>
          )}
        </span>
      </p>
      <div className="flex items-start gap-2 text-sm" data-testid="sms-reach">
        <MessageSquareText aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
        <div className="flex flex-col gap-1">
          <span>
            {sms.total > 0
              ? t('dashboard.review.smsReach', {
                  count: sms.total,
                  n: n(sms.total),
                  parts: t('dashboard.confirm.smsParts', { count: sms.parts, n: n(sms.parts) }),
                })
              : t('dashboard.review.smsReachNone')}
            {sms.test_only && <span className="block font-semibold">{t('dashboard.review.smsTestOnly')}</span>}
            {sms.by_ward.length > 1 && (
              <span className="block text-muted-foreground">
                {sms.by_ward.map((w) => `${localized(w, 'name', language)}: ${n(w.recipients)}`).join(' · ')}
              </span>
            )}
          </span>
          <details className="text-muted-foreground">
            <summary className="cursor-pointer font-semibold text-foreground">{t('dashboard.review.smsPreview')}</summary>
            <ul className="mt-2 flex flex-col gap-2">
              {sms.preview.map((p) => (
                <li key={p.language} className="rounded-md bg-muted p-2">
                  <span className="block text-xs font-semibold">
                    {t(`dashboard.sms.languages.${p.language}`)} ·{' '}
                    {t('dashboard.confirm.smsParts', { count: p.parts, n: n(p.parts) })} · {p.encoding}
                  </span>
                  <span lang={p.language} className="text-foreground">{p.text}</span>
                </li>
              ))}
            </ul>
          </details>
        </div>
      </div>
      {sentAnything ? (
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border text-muted-foreground">
            <tr>
              <th scope="col" className="py-2 pr-3"><span className="sr-only">{t('dashboard.review.channel')}</span></th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.overview.sent')}</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.overview.failed')}</th>
              <th scope="col" className="py-2">{t('dashboard.overview.queued')}</th>
            </tr>
          </thead>
          <tbody>
            {(['PUSH', 'SMS'] as const).map((channel) => (
              <tr key={channel} className="border-b border-border last:border-0">
                <th scope="row" className="py-2 pr-3 font-semibold">{t(`dashboard.review.${channel === 'PUSH' ? 'push' : 'sms'}`)}</th>
                <td className="py-2 pr-3">{n(review.deliveries[channel].SENT)}</td>
                <td className={review.deliveries[channel].FAILED ? 'py-2 pr-3 font-bold text-destructive' : 'py-2 pr-3'}>
                  {n(review.deliveries[channel].FAILED)}
                </td>
                <td className="py-2">{n(review.deliveries[channel].QUEUED)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-sm text-muted-foreground">{t('dashboard.review.notPublished')}</p>
      )}
    </Card>
  )
}
