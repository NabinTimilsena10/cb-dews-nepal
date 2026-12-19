import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { SEVERITY_STYLES } from '@/lib/severity'
import type { Level } from '@/lib/types'
import { cn } from '@/lib/utils'

/** A risk level or alert severity: always colour + icon + words. */
export function SeverityBadge({ level, size = 'md', className }: { level: Level; size?: 'md' | 'lg'; className?: string }) {
  const { t } = useTranslation()
  const style = SEVERITY_STYLES[level]
  const Icon = style.icon
  return (
    <Badge
      data-level={level}
      className={cn(
        style.badge,
        'uppercase tracking-wide',
        size === 'lg' && 'px-3 py-1 text-base [&>svg]:size-5',
        className,
      )}
    >
      <Icon aria-hidden="true" data-icon={level} />
      {t(`level.${level}`)}
    </Badge>
  )
}
