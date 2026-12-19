import { RefreshCw, TriangleAlert } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { useLanguage } from '@/i18n'
import { formatDateTime, formatRelative, isOlderThan } from '@/lib/format'

/** When weather data was last downloaded. Warns if it is old, because then risk may be UNKNOWN. */
export function LastUpdated({ at }: { at: string | null }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const stale = at !== null && isOlderThan(at, 60)

  return (
    <div className="flex flex-col gap-1 text-sm">
      <p className="flex flex-wrap items-center gap-x-1.5">
        <RefreshCw aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
        <span className="font-semibold">{t('risk.lastUpdate')}:</span>
        {at ? (
          <time dateTime={at}>
            {formatDateTime(at, language)} ({formatRelative(at, language)})
          </time>
        ) : (
          <span>{t('risk.noData')}</span>
        )}
      </p>
      {stale && (
        <p className="flex items-start gap-1.5 font-semibold text-amber-800">
          <TriangleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {t('risk.stale')}
        </p>
      )}
    </div>
  )
}
