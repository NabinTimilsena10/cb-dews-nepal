import { FlaskConical } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

/** Shown on anything based on SIMULATED data, so nobody mistakes a demo for reality. */
export function DemoBadge({ className }: { className?: string }) {
  const { t } = useTranslation()
  return (
    <Badge data-testid="demo-badge" className={cn('bg-demo text-demo-fg tracking-wide', className)}>
      <FlaskConical aria-hidden="true" />
      {t('demo.badge')}
    </Badge>
  )
}
