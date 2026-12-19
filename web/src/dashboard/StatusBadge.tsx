import { Ban, CircleCheck, FilePen, Megaphone, type LucideIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

import type { AlertStatus } from './types'

/** Alert status: neutral colours (severity colours are kept for risk) + icon + word. */
const STYLES: Record<AlertStatus, { icon: LucideIcon; className: string }> = {
  DRAFT: { icon: FilePen, className: 'border-amber-500 bg-amber-100 text-amber-950' },
  APPROVED: { icon: CircleCheck, className: 'border-sky-600 bg-sky-50 text-sky-950' },
  PUBLISHED: { icon: Megaphone, className: 'border-transparent bg-brand text-white' },
  CANCELLED: { icon: Ban, className: 'border-slate-400 bg-slate-100 text-slate-700' },
}

export function StatusBadge({ status, className }: { status: AlertStatus; className?: string }) {
  const { t } = useTranslation()
  const { icon: Icon, className: style } = STYLES[status]
  return (
    <Badge data-status={status} className={cn(style, className)}>
      <Icon aria-hidden="true" />
      {t(`dashboard.status.${status}`)}
    </Badge>
  )
}
