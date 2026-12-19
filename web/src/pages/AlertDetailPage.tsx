import { ArrowLeft, ExternalLink, History } from 'lucide-react'
import type * as React from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'

import { HazardLabel } from '@/components/HazardLabel'
import { SeverityBadge } from '@/components/SeverityBadge'
import { SourceBadge } from '@/components/SourceBadge'
import { EmptyState, ErrorState, LoadingRegion } from '@/components/States'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage, type Language } from '@/i18n'
import { ApiError } from '@/lib/api'
import { formatDateTime, formatRelative } from '@/lib/format'
import { useAlert, useWards } from '@/lib/queries'
import { SEVERITY_STYLES } from '@/lib/severity'
import type { Alert } from '@/lib/types'
import { cn } from '@/lib/utils'

/** /alerts/:id — one published alert, in both languages. */
export function AlertDetailPage() {
  const { id = '' } = useParams()
  // Only whole numbers are alert ids; anything else is "not found" without asking the server.
  return /^\d+$/.test(id) ? <AlertDetail id={Number(id)} /> : <AlertNotFound />
}

function AlertDetail({ id }: { id: number }) {
  const { t } = useTranslation()
  const alert = useAlert(id)

  if (alert.isPending) {
    return (
      <LoadingRegion className="flex flex-col gap-4">
        <Skeleton className="h-10 w-3/4" />
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-72" />
      </LoadingRegion>
    )
  }
  if (alert.isError) {
    if (alert.error instanceof ApiError && alert.error.status === 404) return <AlertNotFound />
    return <ErrorState message={t('alerts.loadError')} error={alert.error} onRetry={() => void alert.refetch()} />
  }
  return <AlertView alert={alert.data} />
}

function AlertView({ alert }: { alert: Alert }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const wards = useWards()
  const other: Language = language === 'en' ? 'ne' : 'en'

  const wardNames = alert.wards.map((id) => {
    const ward = wards.data?.features.find((w) => w.id === id)
    return ward ? localized(ward.properties, 'name', language) : `#${id}`
  })

  return (
    <article className="flex flex-col gap-6" aria-labelledby="alert-title">
      <title>{`${localized(alert, 'title', language)} · ${t('app.name')}`}</title>
      <BackLink />

      <SourceBadge sourceType={alert.source_type} sourceName={alert.source_name} />

      <header className={cn('flex flex-col gap-3 border-l-8 ps-4', SEVERITY_STYLES[alert.severity].edge)}>
        <h1 id="alert-title">{localized(alert, 'title', language)}</h1>
        <div className="flex flex-wrap items-center gap-3">
          <SeverityBadge level={alert.severity} size="lg" />
          <HazardLabel hazard={alert.hazard} className="font-semibold" />
        </div>
      </header>

      {!alert.is_active && (
        <p role="status" className="flex items-center gap-2 rounded-md border border-border bg-muted p-3 font-semibold">
          <History aria-hidden="true" className="size-5 shrink-0" />
          {t('alerts.expired')}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="flex flex-col gap-6">
          <AlertContent alert={alert} language={language} />
          <AlertContent alert={alert} language={other} secondary />
        </div>

        <Card className="h-fit">
          <dl className="flex flex-col gap-4 text-sm">
            <Fact label={t('alerts.severity')}>
              <SeverityBadge level={alert.severity} />
            </Fact>
            <Fact label={t('alerts.hazard')}>
              <HazardLabel hazard={alert.hazard} />
            </Fact>
            <Fact label={t('source.label')}>
              {t(`source.${alert.source_type}`)}
              {alert.source_name && <span className="block text-muted-foreground">{alert.source_name}</span>}
              {alert.source_url && (
                <a href={alert.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold">
                  {t('alerts.officialNotice')}
                  <ExternalLink aria-hidden="true" className="size-4" />
                </a>
              )}
            </Fact>
            <Fact label={t('alerts.wards')}>{wardNames.join(', ')}</Fact>
            {alert.published_at && (
              <Fact label={t('alerts.publishedLabel')}>
                <time dateTime={alert.published_at}>{formatDateTime(alert.published_at, language)}</time>
              </Fact>
            )}
            <Fact label={t('alerts.expiry')}>
              <time dateTime={alert.expires_at}>{formatDateTime(alert.expires_at, language)}</time>
              <span className="block text-muted-foreground">({formatRelative(alert.expires_at, language)})</span>
            </Fact>
          </dl>
          {alert.supersedes && (
            <p className="text-sm">
              <Link to={`/alerts/${alert.supersedes}`}>{t('alerts.supersedes', { id: alert.supersedes })}</Link>
            </p>
          )}
        </Card>
      </div>
    </article>
  )
}

/** Message and instructions in one language. The second language is shown smaller, below. */
function AlertContent({ alert, language, secondary = false }: { alert: Alert; language: Language; secondary?: boolean }) {
  const { t } = useTranslation()
  if (secondary) {
    return (
      <section aria-labelledby="other-language" className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4 text-sm">
        <h2 id="other-language" className="text-base font-semibold text-muted-foreground">
          {t('alerts.otherLanguage')}
        </h2>
        <div lang={language} className="flex flex-col gap-3">
          <p className="font-semibold">{localized(alert, 'title', language)}</p>
          <div>
            <h3 className="text-sm">{t('alerts.message', { lng: language })}</h3>
            <p className="whitespace-pre-line">{localized(alert, 'message', language)}</p>
          </div>
          <div>
            <h3 className="text-sm">{t('alerts.whatToDo', { lng: language })}</h3>
            <p className="whitespace-pre-line">{localized(alert, 'instructions', language)}</p>
          </div>
        </div>
      </section>
    )
  }
  return (
    <div className="flex flex-col gap-4">
      <section className="flex flex-col gap-1" aria-labelledby="alert-message">
        <h2 id="alert-message" className="text-xl">{t('alerts.message')}</h2>
        <p className="whitespace-pre-line">{localized(alert, 'message', language)}</p>
      </section>
      <section className="flex flex-col gap-1 rounded-lg bg-brand-light/70 p-4" aria-labelledby="alert-what-to-do">
        <h2 id="alert-what-to-do" className="text-xl">{t('alerts.whatToDo')}</h2>
        <p className="whitespace-pre-line">{localized(alert, 'instructions', language)}</p>
      </section>
    </div>
  )
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <dt className="font-semibold text-muted-foreground">{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function BackLink() {
  const { t } = useTranslation()
  return (
    <Link to="/" className="inline-flex items-center gap-1 self-start font-semibold">
      <ArrowLeft aria-hidden="true" className="size-4" />
      {t('alerts.back')}
    </Link>
  )
}

function AlertNotFound() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-4">
      <title>{`${t('alerts.notFoundTitle')} · ${t('app.name')}`}</title>
      <BackLink />
      <h1>{t('alerts.notFoundTitle')}</h1>
      <EmptyState>{t('alerts.notFound')}</EmptyState>
    </div>
  )
}
