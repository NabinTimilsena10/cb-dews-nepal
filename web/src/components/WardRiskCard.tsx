import { Clock } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { DemoBadge } from '@/components/DemoBadge'
import { HazardLabel } from '@/components/HazardLabel'
import { SeverityBadge } from '@/components/SeverityBadge'
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card'
import { localized, useLanguage } from '@/i18n'
import { formatDateTime, formatNumber, formatRelative } from '@/lib/format'
import { combinedLevel } from '@/lib/risk'
import { SEVERITY_STYLES } from '@/lib/severity'
import type { RiskAssessment } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * One pilot ward: its highest level as the main badge (same rule as the map: UNKNOWN ranks
 * above LOW, so a ward with missing data never looks safe), then one compact row per hazard.
 * isDemoWard = the ward itself is SIMULATED (demo boundary), as marked on the map page.
 */
export function WardRiskCard({ assessments, isDemoWard }: { assessments: RiskAssessment[]; isDemoWard: boolean }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const first = assessments[0]
  const level = combinedLevel(assessments.map((a) => a.level))
  const unknown = level === 'UNKNOWN'
  const demo = isDemoWard || assessments.some((a) => a.data_source === 'SIMULATED')
  const headingId = `ward-risk-${first.ward}`
  const latest = assessments
    .map((a) => a.assessed_at)
    .filter((at) => at !== null)
    .sort()
    .at(-1)

  return (
    <Card
      data-level={level}
      aria-labelledby={headingId}
      className={cn('border-l-8', SEVERITY_STYLES[level].edge, unknown && 'border-dashed bg-muted/50')}
    >
      <CardHeader className="gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 id={headingId} className="me-auto text-xl">
            {localized(first, 'ward_name', language)}
          </h3>
          {demo && <DemoBadge />}
        </div>
        <SeverityBadge level={level} size="lg" />
        <p className={cn('text-sm', unknown && 'font-semibold')}>{t(`levelHelp.${level}`)}</p>
      </CardHeader>

      <CardContent className="gap-0 divide-y divide-border rounded-md border border-border bg-card">
        {assessments.map((assessment) => (
          <HazardRow key={assessment.hazard} assessment={assessment} />
        ))}
      </CardContent>

      <CardFooter className="mt-auto">
        <Clock aria-hidden="true" className="size-4 shrink-0" />
        {latest ? (
          <time dateTime={latest} title={formatDateTime(latest, language)}>
            {t('risk.assessedAt', { time: formatRelative(latest, language) })}
          </time>
        ) : (
          <span>{t('risk.notAssessed')}</span>
        )}
      </CardFooter>
    </Card>
  )
}

/** Flood or Landslide: its own level, the reason, rain values on one line, the data source below. */
function HazardRow({ assessment }: { assessment: RiskAssessment }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const source = assessment.data_source
  const rain = source ? assessment.metrics[source] : undefined

  return (
    <div data-hazard={assessment.hazard} className="flex flex-col gap-1 px-3 py-2.5">
      <div className="flex items-center justify-between gap-3">
        <HazardLabel hazard={assessment.hazard} className="font-semibold" />
        <SeverityBadge level={assessment.level} className="text-xs" />
      </div>

      {assessment.triggered_by.map((trigger) => (
        <p key={`${trigger.metric}-${trigger.data_source}`} className="text-sm">
          <span className="font-semibold">{t('risk.why')}:</span>{' '}
          {t('risk.ruleValue', {
            metric: t(`metric.${trigger.metric}` as 'metric.RAIN_1H', { defaultValue: trigger.metric }),
            value: formatNumber(trigger.value, language),
            threshold: formatNumber(trigger.threshold, language),
          })}
        </p>
      ))}

      {rain && rain.RAIN_1H != null && rain.RAIN_24H != null && (
        // Each value is kept whole (nowrap); on a very narrow screen the line breaks between them.
        <p data-testid="rain-line" className="flex flex-wrap gap-x-1.5 text-sm">
          <span className="font-semibold">{t('risk.rainLabel')}:</span>{' '}
          <span className="whitespace-nowrap">{t('risk.rain1h', { value: formatNumber(rain.RAIN_1H, language) })}</span>{' '}
          <span aria-hidden="true">·</span>{' '}
          <span className="whitespace-nowrap">{t('risk.rain24h', { value: formatNumber(rain.RAIN_24H, language) })}</span>
        </p>
      )}
      {source && (
        <p className={cn('text-xs text-muted-foreground', source === 'SIMULATED' && 'font-semibold text-demo')}>
          {t('risk.dataFrom', { source: t(`dataSource.${source}`) })}
        </p>
      )}
    </div>
  )
}
