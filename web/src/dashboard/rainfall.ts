/**
 * Turns GET /api/dashboard/rainfall/ into the columns the chart draws: one row per hour,
 * with separate columns for observed (MODELLED), forecast and SIMULATED rain, so each is
 * drawn differently. Missing hours are null (a gap), never 0: no data is not "no rain".
 */
import type { Language } from '@/i18n'
import { toDevanagariDigits } from '@/lib/format'
import type { RiskHazard } from '@/lib/types'

import type { Rainfall, Threshold } from './types'

export interface ChartColumns {
  /** End of each hour, in seconds since 1970 (uPlot's x values). */
  hours: number[]
  observed: (number | null)[]
  forecast: (number | null)[]
  simulated: (number | null)[]
  /** Seconds since 1970 of "now", for the dividing line. */
  now: number
}

const HOUR = 3600
const NEPAL_OFFSET = (5 * 60 + 45) * 60 // seconds

export function chartColumns(data: Rainfall): ChartColumns {
  const now = Math.floor(new Date(data.now).getTime() / 1000)
  // Hours end on the hour in NEPAL time (like Open-Meteo and simulate_rain). Nepal is
  // UTC+5:45, so 14:00 in Nepal is 08:15 UTC: align to Nepal's hours, not UTC's.
  const lastHour = Math.floor((now + NEPAL_OFFSET) / HOUR) * HOUR - NEPAL_OFFSET
  const first = lastHour - (data.past_hours - 1) * HOUR
  const hours: number[] = []
  for (let t = first; t <= lastHour + data.forecast_hours * HOUR; t += HOUR) hours.push(t)
  const index = new Map(hours.map((t, i) => [t, i]))
  const empty = () => hours.map(() => null as number | null)
  const columns = { hours, observed: empty(), forecast: empty(), simulated: empty(), now }

  for (const point of data.series) {
    const i = index.get(Math.floor(new Date(point.observed_at).getTime() / 1000))
    if (i === undefined) continue // not on a whole hour or outside the window
    const column = point.source === 'SIMULATED' ? 'simulated' : point.is_forecast ? 'forecast' : 'observed'
    columns[column][i] = point.rainfall_mm
  }
  return columns
}

export interface ThresholdLine {
  level: 'MODERATE' | 'HIGH' | 'CRITICAL'
  mm: number
}

/** The hourly (RAIN_1H) threshold lines for one hazard: an hourly bar can be compared with them. */
export function thresholdLines(thresholds: Threshold[], hazard: RiskHazard): ThresholdLine[] {
  const rule = thresholds.find((t) => t.hazard === hazard && t.metric === 'RAIN_1H')
  if (!rule) return []
  return [
    { level: 'MODERATE', mm: rule.moderate_mm },
    { level: 'HIGH', mm: rule.high_mm },
    { level: 'CRITICAL', mm: rule.critical_mm },
  ]
}

/** Totals for the summary under the chart: past 1/24/72 h (observed and SIMULATED) and next 24 h. */
export function totals(columns: ChartColumns) {
  const pastIndex = columns.hours.findLastIndex((t) => t <= columns.now)
  const sum = (values: (number | null)[], from: number, to: number) => {
    const slice = values.slice(Math.max(0, from), to + 1).filter((v): v is number => v !== null)
    return slice.length ? Math.round(slice.reduce((a, b) => a + b, 0) * 10) / 10 : null
  }
  const past = (values: (number | null)[], hours: number) => sum(values, pastIndex - hours + 1, pastIndex)
  return {
    observed: { h1: past(columns.observed, 1), h24: past(columns.observed, 24), h72: past(columns.observed, 72) },
    simulated: { h1: past(columns.simulated, 1), h24: past(columns.simulated, 24), h72: past(columns.simulated, 72) },
    forecast24: sum(columns.forecast, pastIndex + 1, columns.hours.length - 1),
  }
}

/** The y-axis top: the highest bar or the CRITICAL line, plus room for its label. */
export function yMax(columns: ChartColumns, lines: ThresholdLine[]): number {
  const values = [...columns.observed, ...columns.forecast, ...columns.simulated].filter((v): v is number => v !== null)
  const top = Math.max(1, ...values, ...lines.map((l) => l.mm))
  return Math.ceil((top * 1.12) / 5) * 5
}

/** Chart colours. Teal + purple pass the dataviz colour-blind check on white. */
export const CHART_COLORS = {
  observed: '#00897b',
  simulated: '#7b1fa2',
  forecastFill: 'rgba(0, 137, 123, 0.18)',
  text: '#0f172a',
  muted: '#475569',
  grid: '#e2e8f0',
  forecastArea: 'rgba(71, 85, 105, 0.07)',
  now: '#0f172a',
} as const

/** Same stroke colours as the map lines (lib/severity.ts): dark enough to see on white. */
export const LINE_COLORS: Record<ThresholdLine['level'], string> = {
  MODERATE: '#9a7b00',
  HIGH: '#e65100',
  CRITICAL: '#c62828',
}

const NE_MONTHS = ['जन', 'फेब', 'मार्च', 'अप्रि', 'मे', 'जुन', 'जुला', 'अग', 'सेप्टे', 'अक्टो', 'नोभे', 'डिसे']
const EN_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** "14:00", or "19 Dec 00:00" at midnight, on a Nepal clock. */
export function hourLabel(seconds: number, language: Language, withDay = false): string {
  const d = new Date((seconds + NEPAL_OFFSET) * 1000)
  const time = `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`
  const day = `${d.getUTCDate()} ${(language === 'ne' ? NE_MONTHS : EN_MONTHS)[d.getUTCMonth()]}`
  // On the axis, midnight shows only the day ("19 Dec"); the tooltip and table show both.
  const text = withDay ? `${day} ${time}` : d.getUTCHours() === 0 && d.getUTCMinutes() === 0 ? day : time
  return language === 'ne' ? toDevanagariDigits(text) : text
}
