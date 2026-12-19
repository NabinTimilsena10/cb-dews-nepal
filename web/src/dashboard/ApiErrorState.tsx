import { useTranslation } from 'react-i18next'

import { ErrorState } from '@/components/States'
import { useLanguage } from '@/i18n'
import { ApiError } from '@/lib/api'
import { formatNumber } from '@/lib/format'

/** A friendly sentence for an API error: rate limit, not allowed, offline, or the server's own reason. */
// eslint-disable-next-line react-refresh/only-export-components -- shared with the form and dialogs
export function useErrorText() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  return (error: unknown, fallback: string): string => {
    if (!(error instanceof ApiError)) return fallback
    if (error.status === 429) {
      const seconds = error.retryAfter ?? 60
      return t('dashboard.rateLimited', { count: seconds, n: formatNumber(seconds, language) })
    }
    if (error.status === 403) return t('dashboard.forbidden')
    if (error.status === 0) return t('common.offline')
    if (error.status === 400 && error.message && !error.message.startsWith('HTTP')) return error.message
    return fallback
  }
}

export function ApiErrorState({ error, onRetry, message }: { error: unknown; onRetry?: () => void; message?: string }) {
  const { t } = useTranslation()
  const text = useErrorText()
  return <ErrorState message={text(error, message ?? t('dashboard.loadError'))} error={error} onRetry={onRetry} />
}
