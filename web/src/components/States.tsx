import { CloudOff, Inbox } from 'lucide-react'
import type * as React from 'react'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'

/** Something failed to load: say what, why (if known) and offer a retry. */
export function ErrorState({
  message,
  error,
  onRetry,
  className,
}: {
  message: string
  error?: unknown
  onRetry?: () => void
  className?: string
}) {
  const { t } = useTranslation()
  const offline = error instanceof ApiError && error.status === 0
  return (
    <div role="alert" className={cn('flex flex-col items-start gap-3 rounded-lg border border-destructive/40 bg-red-50 p-4', className)}>
      <p className="flex items-start gap-2 font-semibold text-destructive">
        <CloudOff aria-hidden="true" className="mt-1 size-5 shrink-0" />
        <span>
          {message}
          {offline && <span className="block text-sm font-normal text-foreground">{t('common.offline')}</span>}
        </span>
      </p>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          {t('common.retry')}
        </Button>
      )}
    </div>
  )
}

/** Nothing to show. Not an error, but still explained. */
export function EmptyState({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={cn('flex items-start gap-3 rounded-lg border border-dashed border-border bg-card p-4 text-muted-foreground', className)}>
      <Inbox aria-hidden="true" className="mt-1 size-5 shrink-0" />
      <div className="flex flex-col gap-1">{children}</div>
    </div>
  )
}

/** Screen readers hear "Loading…" while sighted users see skeletons. */
export function LoadingRegion({ children, className }: { children: React.ReactNode; className?: string }) {
  const { t } = useTranslation()
  return (
    <div aria-busy="true" className={className}>
      <span className="sr-only" role="status">
        {t('common.loading')}
      </span>
      {children}
    </div>
  )
}
