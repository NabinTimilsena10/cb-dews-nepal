import { ArrowDown, BellRing } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { LastUpdated } from '@/components/LastUpdated'
import { SeverityBadge } from '@/components/SeverityBadge'
import { localized, useLanguage } from '@/i18n'
import { formatNumber } from '@/lib/format'
import { combinedLevel, isUrgent, wardsAtLevel, worseLevel } from '@/lib/risk'
import { SEVERITY_STYLES } from '@/lib/severity'
import type { Alert, Level, RiskAssessment } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * The first thing on the home page: the highest level across all pilot wards, active alerts
 * and the last data update. Calm (white card) normally; full colour when any ward is HIGH or
 * CRITICAL or an alert is active. Always colour + icon + words.
 */
export function StatusBanner({
  byWard,
  lastUpdated,
  alerts,
}: {
  byWard: Map<number, RiskAssessment[]>
  lastUpdated: string | null
  /** undefined while the alerts are still loading (or failed): then no alert line is shown */
  alerts: Alert[] | undefined
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()

  const overall = combinedLevel([...byWard.values()].flat().map((a) => a.level))
  const alertCount = alerts?.length ?? 0
  const urgent = isUrgent(overall, alertCount)
  // The banner's colour: the worse of the risk level and the most severe active alert.
  const colour: Level = (alerts ?? []).reduce<Level>((worst, alert) => worseLevel(worst, alert.severity), overall)
  const wards = wardsAtLevel(byWard, overall, (a) => localized(a, 'ward_name', language))
  const allSame = wards.length === byWard.size
  const Icon = SEVERITY_STYLES[colour].icon

  return (
    <section
      aria-label={t('status.label')}
      data-urgent={urgent}
      data-level={overall}
      className={cn(
        'overflow-hidden rounded-lg border border-border shadow-sm',
        urgent ? 'border-transparent' : ['border-l-8 bg-card', SEVERITY_STYLES[overall].edge],
        !urgent && overall === 'UNKNOWN' && 'border-dashed',
      )}
    >
      <div className={cn('flex items-start gap-3 p-4 sm:p-5', urgent && SEVERITY_STYLES[colour].badge)}>
        {urgent && <Icon aria-hidden="true" className="mt-0.5 size-8 shrink-0" />}
        <div className="flex flex-col gap-2">
          <p aria-live="polite" className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xl font-bold sm:text-2xl">
            <span>{allSame ? t('status.allPrefix') : t('status.highestPrefix')}</span>
            {/* On the coloured banner the badge is a white chip: the banner itself shows the colour. */}
            <SeverityBadge level={overall} size="lg" className={cn(urgent && 'bg-white text-black shadow-sm')} />
            {!allSame && <span>{t('status.inWards', { wards: wards.join(', ') })}</span>}
          </p>
          <p className={cn('text-sm', overall === 'UNKNOWN' && 'font-semibold')}>{t(`levelHelp.${overall}`)}</p>

          {alertCount > 0 && (
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-lg font-bold">
              <span className="flex items-center gap-2">
                <BellRing aria-hidden="true" className="size-5 shrink-0" />
                {t('status.activeAlerts', { count: formatNumber(alertCount, language) })}
              </span>
              <a href="#alerts-title" className="inline-flex items-center gap-1 text-base text-inherit underline">
                {t('status.readAlerts')}
                <ArrowDown aria-hidden="true" className="size-4" />
              </a>
            </p>
          )}
          {alerts && alertCount === 0 && <p className={cn('text-sm', !urgent && 'text-muted-foreground')}>{t('status.noAlerts')}</p>}
        </div>
      </div>

      {/* On a white strip, so the text stays readable whatever the banner colour. */}
      <div className={cn('border-t border-border bg-card px-4 py-2 sm:px-5', urgent && 'border-transparent')}>
        <LastUpdated at={lastUpdated} />
      </div>
    </section>
  )
}
