import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { DemoBadge } from '@/components/DemoBadge'
import { LastUpdated } from '@/components/LastUpdated'
import { EmptyState, LoadingRegion } from '@/components/States'
import { Card } from '@/components/ui/card'
import { Field, Select } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { formatNumber } from '@/lib/format'
import type { RiskHazard } from '@/lib/types'

import { ApiErrorState } from './ApiErrorState'
import { useRainfall } from './queries'
import { CHART_COLORS, chartColumns, hourLabel, LINE_COLORS, thresholdLines, totals, yMax, type ChartColumns } from './rainfall'
import { RainfallChart } from './RainfallChart'
import type { Rainfall } from './types'
import { useStaffWards, useWardLabel } from './wards'

/** Rainfall per ward: last 72 h + next 24 h, with the hourly threshold lines. (Default export: loaded lazily.) */
export default function RainfallPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const wards = useStaffWards()
  const wardLabel = useWardLabel()
  // Real pilot wards first (the list is ordered that way), then the TEST wards.
  const pilot = wards.data?.features.filter((w) => w.properties.is_pilot || w.properties.is_test) ?? []
  const wardId = Number(params.get('ward')) || (pilot[0] ? Number(pilot[0].id) : undefined)
  const hazard: RiskHazard = params.get('hazard') === 'LANDSLIDE' ? 'LANDSLIDE' : 'FLOOD'
  const rainfall = useRainfall(wardId)

  function choose(key: 'ward' | 'hazard', value: string) {
    const next = new URLSearchParams(params)
    next.set(key, value)
    setParams(next, { replace: true })
  }

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.rainfall.title')} · ${t('dashboard.title')}`}</title>
      <div className="flex flex-col gap-1">
        <h1>{t('dashboard.rainfall.title')}</h1>
        <p className="text-muted-foreground">{t('dashboard.rainfall.intro')}</p>
      </div>
      <div className="grid gap-3 rounded-lg border border-border bg-card p-4 sm:grid-cols-2">
        <Field id="r-ward" label={t('dashboard.rainfall.ward')}>
          <Select id="r-ward" value={wardId ?? ''} onChange={(e) => choose('ward', e.target.value)}>
            {pilot.map((w) => (
              <option key={w.id} value={w.id}>{wardLabel(w)}</option>
            ))}
          </Select>
        </Field>
        <Field id="r-hazard" label={t('dashboard.rainfall.hazard')}>
          <Select id="r-hazard" value={hazard} onChange={(e) => choose('hazard', e.target.value)}>
            <option value="FLOOD">{t('hazard.FLOOD')}</option>
            <option value="LANDSLIDE">{t('hazard.LANDSLIDE')}</option>
          </Select>
        </Field>
      </div>
      {wards.isPending || rainfall.isPending ? (
        <LoadingRegion>
          <Skeleton className="h-96" />
        </LoadingRegion>
      ) : rainfall.isError ? (
        <ApiErrorState error={rainfall.error} onRetry={() => void rainfall.refetch()} />
      ) : (
        <RainfallView data={rainfall.data} hazard={hazard} />
      )}
    </div>
  )
}

function RainfallView({ data, hazard }: { data: Rainfall; hazard: RiskHazard }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const columns = useMemo(() => chartColumns(data), [data])
  const lines = useMemo(() => thresholdLines(data.thresholds, hazard), [data, hazard])
  const sums = totals(columns)
  const hasSimulated = columns.simulated.some((v) => v !== null)
  const hasData = data.series.length > 0
  const otherThresholds = data.thresholds.filter((th) => th.metric !== 'RAIN_1H')
  const mm = (v: number | null) => (v === null ? '–' : `${formatNumber(v, language)} mm`)
  const wardName = localized(data.ward, 'name', language)

  return (
    <>
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2">
            {wardName}
            {hasSimulated && <DemoBadge />}
          </h2>
          <LastUpdated at={data.last_updated} />
        </div>
        {!hasData ? (
          <EmptyState>{t('dashboard.rainfall.noData')}</EmptyState>
        ) : (
          <RainfallChart columns={columns} lines={lines} yMax={yMax(columns, lines)} label={t('dashboard.rainfall.chartLabel', { ward: wardName })} />
        )}
        <Legend hasSimulated={hasSimulated} hasLines={lines.length > 0} />
        {lines.length === 0 && <p className="text-sm text-muted-foreground">{t('dashboard.rainfall.noThreshold')}</p>}
        <p className="text-sm text-muted-foreground">{t('dashboard.rainfall.modelNote')}</p>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="text-lg">{t('dashboard.rainfall.totals')}</h2>
          <table className="w-full text-left text-sm [&_td]:whitespace-nowrap">
            <thead className="border-b border-border text-muted-foreground">
              <tr>
                <th scope="col" className="py-2 pr-3"><span className="sr-only">{t('dashboard.rainfall.kind')}</span></th>
                <th scope="col" className="py-2 pr-3">{t('dashboard.rainfall.last1h')}</th>
                <th scope="col" className="py-2 pr-3">{t('dashboard.rainfall.last24h')}</th>
                <th scope="col" className="py-2">{t('dashboard.rainfall.last72h')}</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-border">
                <th scope="row" className="py-2 pr-3 font-semibold">{t('dashboard.rainfall.observed')}</th>
                <td className="py-2 pr-3">{mm(sums.observed.h1)}</td>
                <td className="py-2 pr-3">{mm(sums.observed.h24)}</td>
                <td className="py-2">{mm(sums.observed.h72)}</td>
              </tr>
              {hasSimulated && (
                <tr className="border-b border-border">
                  <th scope="row" className="py-2 pr-3 font-semibold">{t('dashboard.rainfall.simulated')}</th>
                  <td className="py-2 pr-3">{mm(sums.simulated.h1)}</td>
                  <td className="py-2 pr-3">{mm(sums.simulated.h24)}</td>
                  <td className="py-2">{mm(sums.simulated.h72)}</td>
                </tr>
              )}
            </tbody>
          </table>
          <p className="text-sm">
            {t('dashboard.rainfall.next24h')}: <strong>{mm(sums.forecast24)}</strong>
          </p>
        </Card>
        <Card>
          <h2 className="text-lg">{t('dashboard.rainfall.allThresholds')}</h2>
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border text-muted-foreground">
              <tr>
                <th scope="col" className="py-2 pr-3">{t('dashboard.review.metric')}</th>
                <th scope="col" className="py-2 pr-3">{t('level.MODERATE')}</th>
                <th scope="col" className="py-2 pr-3">{t('level.HIGH')}</th>
                <th scope="col" className="py-2">{t('level.CRITICAL')}</th>
              </tr>
            </thead>
            <tbody>
              {data.thresholds
                .filter((th) => th.hazard === hazard)
                .map((th) => (
                  <tr key={th.id} className="border-b border-border last:border-0">
                    <th scope="row" className="py-2 pr-3 font-semibold">{t(`metric.${th.metric as 'RAIN_1H'}`)}</th>
                    <td className="py-2 pr-3">{mm(th.moderate_mm)}</td>
                    <td className="py-2 pr-3">{mm(th.high_mm)}</td>
                    <td className="py-2">{mm(th.critical_mm)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
          {otherThresholds.length === 0 && <p className="text-sm text-muted-foreground">{t('dashboard.rainfall.onlyHourly')}</p>}
        </Card>
      </div>

      {hasData && <DataTable columns={columns} />}
    </>
  )
}

function Swatch({ kind }: { kind: 'observed' | 'forecast' | 'simulated' }) {
  const style =
    kind === 'observed'
      ? { background: CHART_COLORS.observed }
      : kind === 'simulated'
        ? { background: CHART_COLORS.simulated }
        : {
            background: `repeating-linear-gradient(135deg, ${CHART_COLORS.forecastFill} 0 3px, ${CHART_COLORS.observed} 3px 4.5px)`,
            outline: `1px dashed ${CHART_COLORS.observed}`,
          }
  return <span aria-hidden="true" className="inline-block h-3.5 w-5 rounded-sm" style={style} />
}

function Legend({ hasSimulated, hasLines }: { hasSimulated: boolean; hasLines: boolean }) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm" aria-label={t('map.legend')} data-testid="rainfall-legend">
      <li className="flex items-center gap-2"><Swatch kind="observed" />{t('dashboard.rainfall.observed')}</li>
      <li className="flex items-center gap-2"><Swatch kind="forecast" />{t('dashboard.rainfall.forecast')}</li>
      {hasSimulated && (
        <li className="flex items-center gap-2"><Swatch kind="simulated" />{t('dashboard.rainfall.simulated')}<DemoBadge /></li>
      )}
      {hasLines &&
        (['MODERATE', 'HIGH', 'CRITICAL'] as const).map((level) => (
          <li key={level} className="flex items-center gap-2">
            <span aria-hidden="true" className="inline-block w-6 border-t-2 border-dashed" style={{ borderColor: LINE_COLORS[level] }} />
            {t('dashboard.rainfall.lineLegend', { level: t(`level.${level}`) })}
          </li>
        ))}
    </ul>
  )
}

/** The same numbers as a table, for screen readers and anyone who prefers reading values. */
function DataTable({ columns }: { columns: ChartColumns }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const mm = (v: number | null) => (v === null ? '–' : formatNumber(v, language))
  const rows = columns.hours
    .map((hour, i) => ({ hour, observed: columns.observed[i], forecast: columns.forecast[i], simulated: columns.simulated[i] }))
    .filter((r) => r.observed !== null || r.forecast !== null || r.simulated !== null)
    .reverse()
  return (
    <details className="rounded-lg border border-border bg-card p-4">
      <summary className="cursor-pointer font-semibold text-brand">{t('dashboard.rainfall.showTable')}</summary>
      <div className="mt-3 max-h-96 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-border bg-card text-muted-foreground">
            <tr>
              <th scope="col" className="py-2 pr-3">{t('dashboard.rainfall.hour')}</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.rainfall.observed')} (mm)</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.rainfall.forecast')} (mm)</th>
              <th scope="col" className="py-2">{t('dashboard.rainfall.simulated')} (mm)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.hour} className="border-b border-border last:border-0">
                <th scope="row" className="py-1.5 pr-3 font-normal">{hourLabel(r.hour, language, true)}</th>
                <td className="py-1.5 pr-3">{mm(r.observed)}</td>
                <td className="py-1.5 pr-3">{mm(r.forecast)}</td>
                <td className="py-1.5">{mm(r.simulated)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
