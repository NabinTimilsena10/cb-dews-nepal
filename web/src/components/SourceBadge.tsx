import { BadgeCheck, FlaskConical, Radar, ShieldUser, Users, type LucideIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import type { SourceType } from '@/lib/types'
import { cn } from '@/lib/utils'

const ICONS: Record<SourceType, LucideIcon> = {
  OFFICIAL: BadgeCheck,
  ADMIN: ShieldUser,
  AUTO_THRESHOLD: Radar,
  COMMUNITY: Users,
  SIMULATED: FlaskConical,
}

/**
 * Where an alert came from (decision D4), always visible.
 * SIMULATED gets a full-width purple banner, like the mobile app.
 */
export function SourceBadge({
  sourceType,
  sourceName,
  className,
}: {
  sourceType: SourceType
  sourceName: string
  className?: string
}) {
  const { t } = useTranslation()
  const Icon = ICONS[sourceType]

  if (sourceType === 'SIMULATED') {
    return (
      <div
        data-testid="demo-badge"
        className={cn('flex items-start gap-2 rounded-md bg-demo px-3 py-2 font-bold tracking-wide text-demo-fg', className)}
      >
        <Icon aria-hidden="true" className="mt-0.5 size-5 shrink-0" />
        <span>
          {t('source.SIMULATED')}
          <span className="block text-sm font-normal tracking-normal">{t('demo.alertBanner')}</span>
        </span>
      </div>
    )
  }

  const name = sourceName.trim()
  return (
    <p className={cn('flex items-center gap-1.5 text-sm font-semibold text-muted-foreground', className)}>
      <Icon aria-hidden="true" className="size-4 shrink-0 text-brand" />
      <span>
        {t('source.label')}: {t(`source.${sourceType}`)}
        {name && ` (${name})`}
      </span>
    </p>
  )
}
