import { ChevronLeft, ChevronRight, FilterX } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'

import { EmptyState, LoadingRegion } from '@/components/States'
import { Button } from '@/components/ui/button'
import { Field, Input, Select } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { useLanguage } from '@/i18n'
import { formatDateTime, formatNumber } from '@/lib/format'

import { ApiErrorState } from './ApiErrorState'
import { nepalDayAfter, nepalDayStart } from './nepalTime'
import { AUDIT_PAGE_SIZE, useAuditActions, useAuditLog, type AuditFilters } from './queries'
import type { AuditEntry } from './types'

/** Read-only list of recorded actions, newest first, with filters kept in the address. */
export function AuditLogPage() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const [params, setParams] = useSearchParams()
  const actions = useAuditActions()
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const offset = Math.max(0, Number(params.get('offset')) || 0)
  const filters: AuditFilters = {
    action: params.get('action') ?? undefined,
    system: params.get('who') === 'system' ? 'true' : undefined,
    target_id: params.get('target') ?? undefined,
    since: nepalDayStart(from) ?? undefined,
    until: nepalDayAfter(to) ?? undefined,
  }
  const log = useAuditLog(filters, offset)

  function setParam(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'offset') next.delete('offset') // a new filter starts at the first page
    setParams(next, { replace: true })
  }

  const n = (v: number) => formatNumber(v, language)
  const anyFilter = ['action', 'who', 'target', 'from', 'to'].some((k) => params.get(k))

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.audit.title')} · ${t('dashboard.title')}`}</title>
      <div className="flex flex-col gap-1">
        <h1>{t('dashboard.audit.title')}</h1>
        <p className="text-muted-foreground">{t('dashboard.audit.intro')}</p>
      </div>

      <fieldset className="grid gap-3 rounded-lg border border-border bg-card p-4 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr_0.8fr_auto] lg:items-end">
        <legend className="px-1 font-semibold">{t('dashboard.alerts.filters')}</legend>
        <Field id="a-action" label={t('dashboard.audit.action')}>
          <Select id="a-action" value={filters.action ?? ''} onChange={(e) => setParam('action', e.target.value)}>
            <option value="">{t('dashboard.alerts.all')}</option>
            {groups(actions.data ?? []).map((group) => (
              <optgroup key={group.prefix} label={group.prefix}>
                <option value={`${group.prefix}.`}>{t('dashboard.audit.allOf', { group: group.prefix })}</option>
                {group.actions.map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </optgroup>
            ))}
          </Select>
        </Field>
        <Field id="a-who" label={t('dashboard.audit.who')}>
          <Select id="a-who" value={params.get('who') ?? ''} onChange={(e) => setParam('who', e.target.value)}>
            <option value="">{t('dashboard.audit.everyone')}</option>
            <option value="system">{t('dashboard.audit.systemOnly')}</option>
          </Select>
        </Field>
        <Field id="a-from" label={t('dashboard.audit.from')}>
          <Input id="a-from" type="date" value={from} onChange={(e) => setParam('from', e.target.value)} />
        </Field>
        <Field id="a-to" label={t('dashboard.audit.to')}>
          <Input id="a-to" type="date" value={to} onChange={(e) => setParam('to', e.target.value)} />
        </Field>
        <Field id="a-target" label={t('dashboard.audit.target')}>
          <Input id="a-target" inputMode="numeric" value={params.get('target') ?? ''} onChange={(e) => setParam('target', e.target.value.trim())} />
        </Field>
        <Button variant="outline" disabled={!anyFilter} onClick={() => setParams({}, { replace: true })}>
          <FilterX aria-hidden="true" />
          {t('dashboard.alerts.clear')}
        </Button>
      </fieldset>

      {log.isPending ? (
        <LoadingRegion className="flex flex-col gap-2">
          <Skeleton className="h-12" />
          <Skeleton className="h-12" />
          <Skeleton className="h-12" />
        </LoadingRegion>
      ) : log.isError ? (
        <ApiErrorState error={log.error} onRetry={() => void log.refetch()} />
      ) : log.data.results.length === 0 ? (
        <EmptyState>{t('dashboard.audit.none')}</EmptyState>
      ) : (
        <section aria-busy={log.isFetching} className="flex flex-col gap-3">
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {t('dashboard.audit.showing', {
              from: n(offset + 1),
              to: n(offset + log.data.results.length),
              total: n(log.data.count),
            })}
          </p>
          <ol className="flex flex-col divide-y divide-border rounded-lg border border-border bg-card" data-testid="audit-rows">
            {log.data.results.map((entry) => (
              <AuditRow key={entry.id} entry={entry} />
            ))}
          </ol>
          <div className="flex justify-between gap-2">
            <Button variant="outline" disabled={!log.data.previous} onClick={() => setParam('offset', String(Math.max(0, offset - AUDIT_PAGE_SIZE)))}>
              <ChevronLeft aria-hidden="true" />
              {t('dashboard.audit.newer')}
            </Button>
            <Button variant="outline" disabled={!log.data.next} onClick={() => setParam('offset', String(offset + AUDIT_PAGE_SIZE))}>
              {t('dashboard.audit.older')}
              <ChevronRight aria-hidden="true" />
            </Button>
          </div>
        </section>
      )}
    </div>
  )
}

/** "alert.approve", "alert.cancel", "risk.engine_run" -> groups "alert" and "risk". */
function groups(actions: string[]) {
  const map = new Map<string, string[]>()
  for (const action of actions) {
    const prefix = action.split('.')[0]
    map.set(prefix, [...(map.get(prefix) ?? []), action])
  }
  return [...map.entries()].map(([prefix, list]) => ({ prefix, actions: list }))
}

function AuditRow({ entry }: { entry: AuditEntry }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  // Alerts and citizen reports link to their own page; other records are shown as text.
  const link =
    entry.target_id && entry.target_type === 'alerts.Alert'
      ? { to: `/dashboard/alerts/${entry.target_id}`, label: t('dashboard.audit.alertTarget', { id: entry.target_id }) }
      : entry.target_id && entry.target_type === 'reports.HazardReport'
        ? { to: `/dashboard/reports/${entry.target_id}`, label: t('dashboard.audit.reportTarget', { id: entry.target_id }) }
        : null
  const details = Object.entries(entry.details)

  return (
    <li className="grid gap-x-4 gap-y-1 p-3 text-sm md:grid-cols-[11rem_12rem_1fr]">
      <time dateTime={entry.created_at} className="text-muted-foreground">
        {formatDateTime(entry.created_at, language)}
      </time>
      <span>
        {entry.actor_name ? (
          <>
            <span className="block font-semibold">{entry.actor_name}</span>
            {entry.actor_role && <span className="block text-muted-foreground">{t(`role.${entry.actor_role as 'ADMIN'}`)}</span>}
          </>
        ) : (
          <span className="font-semibold text-muted-foreground">{t('dashboard.audit.system')}</span>
        )}
      </span>
      <div className="flex min-w-0 flex-col gap-1">
        <p className="flex flex-wrap items-center gap-2">
          <code className="rounded bg-muted px-1.5 py-0.5 font-semibold">{entry.action}</code>
          {entry.target_type &&
            (link ? (
              <Link to={link.to}>{link.label}</Link>
            ) : (
              <span className="text-muted-foreground">
                {entry.target_type} #{entry.target_id}
              </span>
            ))}
        </p>
        {details.length > 0 && (
          <details>
            <summary className="cursor-pointer text-brand">{t('dashboard.audit.details')}</summary>
            <dl className="mt-1 grid gap-x-3 gap-y-0.5 sm:grid-cols-[auto_1fr]">
              {details.map(([key, value]) => (
                <div key={key} className="contents">
                  <dt className="font-semibold text-muted-foreground">{key}</dt>
                  <dd className="break-words whitespace-pre-wrap">{typeof value === 'string' ? value : JSON.stringify(value)}</dd>
                </div>
              ))}
            </dl>
          </details>
        )}
      </div>
    </li>
  )
}
