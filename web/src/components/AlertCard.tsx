import { ArrowRight, CalendarClock, MapPin } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { HazardLabel } from '@/components/HazardLabel'
import { SeverityBadge } from '@/components/SeverityBadge'
import { SourceBadge } from '@/components/SourceBadge'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { localized, useLanguage } from '@/i18n'
import { formatDateTime } from '@/lib/format'
import { SEVERITY_STYLES } from '@/lib/severity'
import type { Alert } from '@/lib/types'
import { cn } from '@/lib/utils'

/** A short view of one active alert, linking to its detail page. */
export function AlertCard({ alert, wardNames }: { alert: Alert; wardNames: string[] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const headingId = `alert-${alert.id}`

  return (
    <Card aria-labelledby={headingId} className={cn('border-l-8', SEVERITY_STYLES[alert.severity].edge)}>
      <SourceBadge sourceType={alert.source_type} sourceName={alert.source_name} />
      <CardHeader className="gap-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <SeverityBadge level={alert.severity} />
          <HazardLabel hazard={alert.hazard} className="text-sm font-semibold" />
        </div>
        <h3 id={headingId} className="text-lg leading-snug">
          <Link to={`/alerts/${alert.id}`} className="text-foreground">
            {localized(alert, 'title', language)}
          </Link>
        </h3>
      </CardHeader>
      <CardContent>
        <p className="line-clamp-3 text-sm">{localized(alert, 'message', language)}</p>
        <dl className="flex flex-col gap-1 text-sm text-muted-foreground">
          {wardNames.length > 0 && (
            <div className="flex items-center gap-1.5">
              <dt>
                <MapPin aria-hidden="true" className="size-4" />
                <span className="sr-only">{t('alerts.wards')}</span>
              </dt>
              <dd>{wardNames.join(', ')}</dd>
            </div>
          )}
          <div className="flex items-center gap-1.5">
            <dt>
              <CalendarClock aria-hidden="true" className="size-4" />
              <span className="sr-only">{t('alerts.expiry')}</span>
            </dt>
            <dd>
              <time dateTime={alert.expires_at}>{t('alerts.expires', { time: formatDateTime(alert.expires_at, language) })}</time>
            </dd>
          </div>
        </dl>
        <Link to={`/alerts/${alert.id}`} className="inline-flex items-center gap-1 self-start font-semibold" aria-describedby={headingId}>
          {t('alerts.readMore')}
          <ArrowRight aria-hidden="true" className="size-4" />
        </Link>
      </CardContent>
    </Card>
  )
}
