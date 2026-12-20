import { ArrowLeft, BellPlus, Copy, MapPinOff, Phone, SearchCheck, ShieldCheck, Undo2, UserRound, XCircle, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import type * as React from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'

import { DemoBadge } from '@/components/DemoBadge'
import { HazardLabel } from '@/components/HazardLabel'
import { LoadingRegion } from '@/components/States'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { describedBy, Field, Input, Textarea } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { useLanguage } from '@/i18n'
import { formatDateTime, formatNumber } from '@/lib/format'

import { ApiErrorState, useErrorText } from './ApiErrorState'
import { ConfirmDialog } from './ConfirmDialog'
import { useCreateAlertFromReport, useReportAction, useReportDetail } from './queries'
import { duplicateOfError, reportConfirmationFor, reportWardName } from './reportConfirmations'
import { ReportMap } from './ReportMap'
import { ReportPhotos } from './ReportPhotos'
import { ReportStatusBadge } from './ReportStatusBadge'
import { StatusBadge } from './StatusBadge'
import { TestRunBadge } from './TestRunBadge'
import type { ReportAction, ReportDetail, ReportStatusAction } from './types'
import { useStaffWards } from './wards'

/** /dashboard/reports/:id: everything about one citizen report, and the review buttons. */
export default function ReportDetailPage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const detail = useReportDetail(id)

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.reportDetail.title', { id })} · ${t('dashboard.title')}`}</title>
      <Link to="/dashboard/reports" className="inline-flex items-center gap-1 self-start font-semibold">
        <ArrowLeft aria-hidden="true" className="size-4" />
        {t('dashboard.reportDetail.back')}
      </Link>
      {detail.isPending ? (
        <LoadingRegion className="flex flex-col gap-4">
          <Skeleton className="h-24" />
          <Skeleton className="h-64" />
        </LoadingRegion>
      ) : detail.isError ? (
        <ApiErrorState error={detail.error} onRetry={() => void detail.refetch()} />
      ) : (
        <DetailContent detail={detail.data} />
      )}
    </div>
  )
}

function DetailContent({ detail }: { detail: ReportDetail }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const { report } = detail
  // The open confirmation dialog. Kept here because both the action buttons and the duplicate
  // hints open it ("Mark as duplicate of #12" opens it with 12 filled in).
  const [dialog, setDialog] = useState<Dialog | null>(null)
  const [done, setDone] = useState<ReportStatusAction | null>(null)
  function openDialog(action: ReportAction, original = '') {
    setDone(null)
    setDialog({ action, original, message: '', openedAt: Date.now() })
  }

  return (
    <>
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-muted-foreground">#{report.id}</span>
          <ReportStatusBadge status={report.status} />
          <HazardLabel hazard={report.hazard_type} className="font-semibold" />
          {report.is_simulated && <DemoBadge />}
          {report.is_test_run && <TestRunBadge />}
        </div>
        <h1 className="break-words">
          {t(`hazard.${report.hazard_type}`)} · {reportWardName(report, language, t)}
        </h1>
        <p className="text-sm text-muted-foreground">
          {t('dashboard.reportDetail.seen')}: <time dateTime={report.observed_at}>{formatDateTime(report.observed_at, language)}</time>
          {' · '}
          {t('dashboard.reportDetail.received')}: <time dateTime={report.created_at}>{formatDateTime(report.created_at, language)}</time>
        </p>
      </header>

      <Actions detail={detail} dialog={dialog} setDialog={setDialog} openDialog={openDialog} done={done} setDone={setDone} />

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="flex flex-col gap-6">
          <Card>
            <CardHeader>
              <h2>{t('dashboard.reportDetail.description')}</h2>
            </CardHeader>
            <p className="whitespace-pre-line break-words" data-testid="report-description">
              {report.description || <span className="text-muted-foreground">{t('dashboard.reportDetail.noDescription')}</span>}
            </p>
          </Card>
          <Card>
            <CardHeader>
              <h2>{t('dashboard.reportDetail.photos')}</h2>
            </CardHeader>
            <ReportPhotos reportId={report.id} photos={detail.photos} />
          </Card>
          <Reporter detail={detail} />
        </div>
        <div className="flex flex-col gap-6">
          <Location detail={detail} />
          <Hints detail={detail} onMarkDuplicate={(id) => openDialog('duplicate', String(id))} />
          <Review detail={detail} />
        </div>
      </div>
    </>
  )
}

const ACTION_BUTTONS: { key: ReportAction; icon: LucideIcon; variant: 'default' | 'outline' }[] = [
  { key: 'start_review', icon: SearchCheck, variant: 'default' },
  { key: 'verify', icon: ShieldCheck, variant: 'default' },
  { key: 'reject', icon: XCircle, variant: 'outline' },
  { key: 'duplicate', icon: Copy, variant: 'outline' },
  { key: 'create_alert', icon: BellPlus, variant: 'default' },
  // A verification made by mistake (e.g. a developer's own test report).
  { key: 'withdraw', icon: Undo2, variant: 'outline' },
]

/** The open dialog: which action, the "duplicate of" number typed so far, the message to the
 * reporter typed so far, and when it opened. */
interface Dialog {
  action: ReportAction
  original: string
  message: string
  openedAt: number
}

/** The longest message to the reporter the server accepts. */
const REPORTER_MESSAGE_MAX = 500

/** The buttons the backend says are allowed now, each behind a confirmation dialog. */
function Actions({
  detail,
  dialog,
  setDialog,
  openDialog,
  done,
  setDone,
}: {
  detail: ReportDetail
  dialog: Dialog | null
  setDialog: (dialog: Dialog | null) => void
  openDialog: (action: ReportAction, original?: string) => void
  done: ReportStatusAction | null
  setDone: (action: ReportStatusAction | null) => void
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const navigate = useNavigate()
  const errorText = useErrorText()
  const { report, allowed_actions: allowed } = detail
  const action = useReportAction(report.id)
  const createAlert = useCreateAlertFromReport(report.id)
  const [originalError, setOriginalError] = useState(false)
  const open = dialog?.action ?? null
  const original = dialog?.original ?? ''

  function confirm(note: string) {
    if (!dialog) return
    if (dialog.action === 'create_alert') {
      createAlert.mutate(undefined, { onSuccess: (alert) => void navigate(`/dashboard/alerts/${alert.id}`) })
      return
    }
    if (dialog.action === 'duplicate' && duplicateOfError(original, report.id)) {
      setOriginalError(true)
      return
    }
    const key = dialog.action
    action.mutate(
      { action: key, note, reporterMessage: dialog.message, duplicateOf: Number(original) },
      {
        onSuccess: () => {
          setDone(key)
          setDialog(null)
        },
      },
    )
  }

  const mutation = open === 'create_alert' ? createAlert : action
  // Only show an error from an attempt made in THIS dialog, not one left from an earlier dialog.
  const failed = mutation.isError && dialog !== null && mutation.submittedAt >= dialog.openedAt
  const visible = ACTION_BUTTONS.filter((b) => allowed.includes(b.key))
  const hintList = detail.duplicate_hints
    .map((h) => `#${h.id} (${t('dashboard.reportDetail.distance', { m: formatNumber(h.distance_m, language) })})`)
    .join(', ')
  const originalMessage = originalError && duplicateOfError(original, report.id) ? t('dashboard.reportConfirm.duplicateOfMissing') : undefined

  return (
    <section aria-label={t('dashboard.reportDetail.actions')} className="flex flex-col gap-3">
      {done && (
        <p role="status" className="rounded-md border border-green-300 bg-green-50 p-3 font-semibold text-green-900" data-testid="action-done">
          {t(`dashboard.reportActions.done.${done}`)}
        </p>
      )}
      {!report.in_pilot_area && (
        <p className="flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 font-semibold text-amber-950" data-testid="outside-pilot">
          <MapPinOff aria-hidden="true" className="mt-0.5 size-5 shrink-0" />
          {t('dashboard.reportDetail.outsideHint')}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {visible.map(({ key, icon: Icon, variant }) => (
          <Button
            key={key}
            variant={variant}
            className={key === 'reject' || key === 'withdraw' ? 'border-destructive text-destructive hover:bg-red-50' : undefined}
            onClick={() => {
              setOriginalError(false)
              openDialog(key, key === 'duplicate' && detail.duplicate_hints[0] ? String(detail.duplicate_hints[0].id) : '')
            }}
          >
            <Icon aria-hidden="true" />
            {key === 'create_alert' ? t('dashboard.reportDetail.createAlert') : t(`dashboard.reportActions.${key}`)}
          </Button>
        ))}
        {allowed.length === 0 && <p className="text-muted-foreground">{t('dashboard.reportDetail.noActions')}</p>}
      </div>
      {allowed.includes('create_alert') && (
        <p className="text-sm text-muted-foreground">{t('dashboard.reportDetail.createAlertHint', { ward: reportWardName(report, language, t) })}</p>
      )}
      {open && (
        <ConfirmDialog
          confirmation={reportConfirmationFor(open, detail, language, t)}
          busy={mutation.isPending}
          error={failed ? errorText(mutation.error, t('dashboard.actions.failed')) : null}
          onClose={() => setDialog(null)}
          onConfirm={confirm}
        >
          {open === 'duplicate' && (
            <Field
              id="duplicate-of"
              label={t('dashboard.reportConfirm.duplicateOf')}
              hint={hintList ? t('dashboard.reportConfirm.duplicateOfHint', { list: hintList }) : t('dashboard.reportConfirm.duplicateOfNone')}
              error={originalMessage}
            >
              <Input
                id="duplicate-of"
                inputMode="numeric"
                value={original}
                onChange={(e) => setDialog({ ...dialog!, original: e.target.value.replace(/\D/g, '') })}
                {...describedBy('duplicate-of', true, originalMessage)}
              />
            </Field>
          )}
          {(open === 'verify' || open === 'reject' || open === 'duplicate' || open === 'withdraw') && (
            <Field id="reporter-message" label={t('dashboard.reportConfirm.reporterMessage')} hint={t('dashboard.reportConfirm.reporterMessageHint')}>
              <Textarea
                id="reporter-message"
                rows={2}
                maxLength={REPORTER_MESSAGE_MAX}
                value={dialog!.message}
                onChange={(e) => setDialog({ ...dialog!, message: e.target.value })}
                {...describedBy('reporter-message', true)}
              />
            </Field>
          )}
        </ConfirmDialog>
      )}
    </section>
  )
}

function Location({ detail }: { detail: ReportDetail }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const wards = useStaffWards()
  const { report } = detail
  const accuracy = report.location_accuracy_m

  return (
    <Card>
      <CardHeader>
        <h2>{t('dashboard.reportDetail.location')}</h2>
      </CardHeader>
      <div className="h-72 overflow-hidden rounded-md border border-border" data-testid="report-location-map">
        <ReportMap reports={[]} focus={report} wards={wards.data?.features ?? []} label={t('dashboard.reportDetail.mapLabel')} className="size-full" />
      </div>
      <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
        <dt className="font-semibold text-muted-foreground">{t('dashboard.reportDetail.ward')}</dt>
        <dd className={report.in_pilot_area ? undefined : 'font-semibold text-amber-900'} data-testid="report-ward">
          {reportWardName(report, language, t)}
        </dd>
        <dt className="font-semibold text-muted-foreground">{t('dashboard.reportDetail.coordinates')}</dt>
        <dd>
          {report.latitude.toFixed(5)}, {report.longitude.toFixed(5)}
        </dd>
      </dl>
      <p className="text-sm text-muted-foreground">
        {report.location_adjusted
          ? t('dashboard.reportDetail.pinMoved')
          : accuracy !== null
            ? t('dashboard.reportDetail.accuracy', { m: formatNumber(Math.round(accuracy), language) })
            : t('dashboard.reportDetail.accuracyUnknown')}
      </p>
    </Card>
  )
}

function Reporter({ detail }: { detail: ReportDetail }) {
  const { t } = useTranslation()
  const { reporter } = detail
  return (
    <Card data-testid="reporter">
      <CardHeader>
        <h2>{t('dashboard.reportDetail.reporter')}</h2>
        <p className="text-sm text-muted-foreground">{t('dashboard.reportDetail.reporterNote')}</p>
      </CardHeader>
      <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
        <dt className="flex items-center gap-1.5 font-semibold text-muted-foreground">
          <UserRound aria-hidden="true" className="size-4" />
          {t('dashboard.reportDetail.name')}
        </dt>
        <dd>
          {reporter.full_name} ({t(`role.${reporter.role as 'CITIZEN'}`)})
        </dd>
        <dt className="flex items-center gap-1.5 font-semibold text-muted-foreground">
          <Phone aria-hidden="true" className="size-4" />
          {t('dashboard.reportDetail.phone')}
        </dt>
        <dd>
          <a href={`tel:${reporter.phone}`}>{reporter.phone}</a>
        </dd>
      </dl>
    </Card>
  )
}

function Hints({ detail, onMarkDuplicate }: { detail: ReportDetail; onMarkDuplicate: (id: number) => void }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const canMark = detail.allowed_actions.includes('duplicate')

  return (
    <Card data-testid="duplicate-hints">
      <CardHeader>
        <h2>{t('dashboard.reportDetail.hintsTitle')}</h2>
        <p className="text-sm text-muted-foreground">
          {t('dashboard.reportDetail.hintsIntro', {
            hazard: t(`hazard.${detail.report.hazard_type}`).toLowerCase(),
            m: formatNumber(detail.duplicate_radius_m, language),
            h: formatNumber(detail.duplicate_window_hours, language),
          })}
        </p>
      </CardHeader>
      {detail.duplicate_hints.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t('dashboard.reportDetail.noHints')}</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {detail.duplicate_hints.map((hint) => (
            <li key={hint.id} className="flex flex-col gap-2 rounded-md border border-border p-3" data-testid="duplicate-hint">
              <span className="flex flex-wrap items-center gap-2">
                <Link to={`/dashboard/reports/${hint.id}`} className="font-semibold">
                  {t('dashboard.reports.open', { id: hint.id })}
                </Link>
                <ReportStatusBadge status={hint.status} className="text-xs" />
                {hint.is_simulated && <DemoBadge className="text-xs" />}
              </span>
              <span className="text-sm text-muted-foreground">
                {t('dashboard.reportDetail.distance', { m: formatNumber(hint.distance_m, language) })} ·{' '}
                {formatDateTime(hint.observed_at, language)}
              </span>
              {canMark && (
                <Button variant="outline" size="sm" className="self-start" onClick={() => onMarkDuplicate(hint.id)}>
                  <Copy aria-hidden="true" />
                  {t('dashboard.reportDetail.markAsDuplicateOf', { id: hint.id })}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function Review({ detail }: { detail: ReportDetail }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const { report } = detail
  const rows: [string, React.ReactNode][] = []
  if (detail.reviewed_by && report.reviewed_at)
    rows.push([t('dashboard.reportDetail.reviewedBy'), `${detail.reviewed_by.full_name}, ${formatDateTime(report.reviewed_at, language)}`])
  if (report.review_note) rows.push([t('dashboard.reportDetail.note'), <span key="n" className="whitespace-pre-line">{report.review_note}</span>])
  if (report.reporter_message)
    rows.push([t('dashboard.reportDetail.reporterMessage'), <span key="m" className="whitespace-pre-line">{report.reporter_message}</span>])
  if (detail.duplicate_of)
    rows.push([
      t('dashboard.reportDetail.duplicateOf'),
      <Link key="d" to={`/dashboard/reports/${detail.duplicate_of.id}`}>#{detail.duplicate_of.id}</Link>,
    ])
  if (detail.duplicates.length)
    rows.push([
      t('dashboard.reportDetail.duplicates'),
      <span key="ds" className="flex flex-wrap gap-2">
        {detail.duplicates.map((d) => (
          <Link key={d.id} to={`/dashboard/reports/${d.id}`}>#{d.id}</Link>
        ))}
      </span>,
    ])
  if (detail.alert)
    rows.push([
      t('dashboard.reportDetail.alertTitle'),
      <span key="a" className="flex flex-wrap items-center gap-2">
        <Link to={`/dashboard/alerts/${detail.alert.id}`} data-testid="report-alert-link">
          {t('dashboard.reportDetail.openAlert', { id: detail.alert.id })}
        </Link>
        <StatusBadge status={detail.alert.status} className="text-xs" />
      </span>,
    ])
  if (rows.length === 0) return null

  return (
    <Card data-testid="review-details">
      <CardHeader>
        <h2>{t('dashboard.reportDetail.reviewTitle')}</h2>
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
