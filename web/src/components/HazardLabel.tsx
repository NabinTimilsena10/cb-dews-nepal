import { CircleAlert, CloudRainWind, Mountain, Waves, type LucideIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import type { AlertHazard } from '@/lib/types'
import { cn } from '@/lib/utils'

const ICONS: Record<AlertHazard, LucideIcon> = {
  FLOOD: Waves,
  LANDSLIDE: Mountain,
  HEAVY_RAIN: CloudRainWind,
  OTHER: CircleAlert,
}

export function HazardLabel({ hazard, className }: { hazard: AlertHazard; className?: string }) {
  const { t } = useTranslation()
  const Icon = ICONS[hazard]
  return (
    <span className={cn('inline-flex items-center gap-1.5', className)}>
      <Icon aria-hidden="true" className="size-4 shrink-0" />
      {t(`hazard.${hazard}`)}
    </span>
  )
}
