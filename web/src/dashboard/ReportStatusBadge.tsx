import { Copy, Inbox, SearchCheck, ShieldCheck, XCircle, type LucideIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

import type { ReportStatus } from './types'

/** Report status: icon + word, in neutral colours (the severity colours are kept for risk).
 * New reports are amber, like draft alerts: both need someone to act. */
const STYLES: Record<ReportStatus, { icon: LucideIcon; className: string }> = {
  SUBMITTED: { icon: Inbox, className: 'border-amber-500 bg-amber-100 text-amber-950' },
  UNDER_REVIEW: { icon: SearchCheck, className: 'border-sky-600 bg-sky-50 text-sky-950' },
  VERIFIED: { icon: ShieldCheck, className: 'border-transparent bg-brand text-white' },
  REJECTED: { icon: XCircle, className: 'border-slate-400 bg-slate-100 text-slate-700' },
  DUPLICATE: { icon: Copy, className: 'border-dashed border-slate-400 bg-slate-100 text-slate-700' },
}

export function ReportStatusBadge({ status, className }: { status: ReportStatus; className?: string }) {
  const { t } = useTranslation()
  const { icon: Icon, className: style } = STYLES[status]
  return (
    <Badge data-report-status={status} className={cn(style, className)}>
      <Icon aria-hidden="true" />
      {t(`dashboard.reportStatus.${status}`)}
    </Badge>
  )
}

/** Map marker colours per status (the same idea as the badge colours). */
// eslint-disable-next-line react-refresh/only-export-components -- shared with the report maps
export const STATUS_MARKER: Record<ReportStatus, { fill: string; stroke: string }> = {
  SUBMITTED: { fill: '#f59e0b', stroke: '#78350f' },
  UNDER_REVIEW: { fill: '#0ea5e9', stroke: '#0c4a6e' },
  VERIFIED: { fill: '#0d47a1', stroke: '#0a3578' }, // the brand blue
  REJECTED: { fill: '#94a3b8', stroke: '#334155' },
  DUPLICATE: { fill: '#cbd5e1', stroke: '#475569' },
}
