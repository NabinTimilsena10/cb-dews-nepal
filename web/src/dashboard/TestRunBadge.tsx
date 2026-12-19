import { Bot } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

/** Marks an alert made by the automated test account, so test runs are never mistaken for real work. */
export function TestRunBadge({ className }: { className?: string }) {
  const { t } = useTranslation()
  return (
    <Badge
      data-testid="test-run-badge"
      title={t('dashboard.testRunHint')}
      className={cn('border-dashed border-slate-500 bg-white text-slate-800', className)}
    >
      <Bot aria-hidden="true" />
      {t('dashboard.testRun')}
    </Badge>
  )
}
