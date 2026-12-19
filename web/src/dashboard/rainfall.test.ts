import { describe, expect, it } from 'vitest'

import { chartColumns, hourLabel, thresholdLines, totals, yMax } from './rainfall'
import type { Rainfall, Threshold } from './types'

// 19 Dec 2026, 14:20 Nepal time = 08:35 UTC. The last full Nepal hour ends at 14:00 NPT = 08:15 UTC.
const NOW = '2026-12-19T08:35:00Z'
const at = (utc: string) => new Date(utc).getTime() / 1000

function data(series: Rainfall['series'], thresholds: Threshold[] = []): Rainfall {
  return { ward: { id: 1, name_en: 'A', name_ne: 'A' }, now: NOW, past_hours: 72, forecast_hours: 24, last_updated: null, series, thresholds }
}

describe('chartColumns', () => {
  it('one column per Nepal hour: 72 back, 24 ahead', () => {
    const c = chartColumns(data([]))
    expect(c.hours).toHaveLength(96)
    expect(c.hours[71]).toBe(at('2026-12-19T08:15:00Z')) // the last past hour ends 14:00 NPT
    expect(c.hours[95]).toBe(at('2026-12-20T08:15:00Z'))
  })

  it('puts observed, forecast and SIMULATED values in separate columns; missing hours are gaps, not 0', () => {
    const c = chartColumns(
      data([
        { observed_at: '2026-12-19T08:15:00Z', source: 'MODELLED', is_forecast: false, rainfall_mm: 2 },
        { observed_at: '2026-12-19T08:15:00Z', source: 'SIMULATED', is_forecast: false, rainfall_mm: 80 },
        { observed_at: '2026-12-19T09:15:00Z', source: 'MODELLED', is_forecast: true, rainfall_mm: 4 },
      ]),
    )
    expect(c.observed[71]).toBe(2)
    expect(c.simulated[71]).toBe(80)
    expect(c.forecast[72]).toBe(4)
    expect(c.observed[70]).toBeNull()
  })

  it('totals: past 1 / 24 / 72 h and the next 24 h', () => {
    const c = chartColumns(
      data([
        { observed_at: '2026-12-19T08:15:00Z', source: 'MODELLED', is_forecast: false, rainfall_mm: 2 },
        { observed_at: '2026-12-18T09:15:00Z', source: 'MODELLED', is_forecast: false, rainfall_mm: 3 }, // 23 h earlier
        { observed_at: '2026-12-17T08:15:00Z', source: 'MODELLED', is_forecast: false, rainfall_mm: 5 }, // 48 h earlier
        { observed_at: '2026-12-19T10:15:00Z', source: 'MODELLED', is_forecast: true, rainfall_mm: 1.5 },
      ]),
    )
    const sums = totals(c)
    expect(sums.observed).toEqual({ h1: 2, h24: 5, h72: 10 })
    expect(sums.simulated.h1).toBeNull()
    expect(sums.forecast24).toBe(1.5)
  })
})

describe('threshold lines', () => {
  const rules: Threshold[] = [
    { id: 1, hazard: 'FLOOD', metric: 'RAIN_1H', ward: null, moderate_mm: 25, high_mm: 50, critical_mm: 75 },
    { id: 2, hazard: 'LANDSLIDE', metric: 'RAIN_24H', ward: null, moderate_mm: 75, high_mm: 100, critical_mm: 150 },
  ]

  it('uses the hourly rule of the chosen hazard', () => {
    expect(thresholdLines(rules, 'FLOOD').map((l) => [l.level, l.mm])).toEqual([['MODERATE', 25], ['HIGH', 50], ['CRITICAL', 75]])
    expect(thresholdLines(rules, 'LANDSLIDE')).toEqual([]) // no hourly landslide rule here
  })

  it('the y axis always shows the CRITICAL line, with room above', () => {
    const c = chartColumns(data([]))
    expect(yMax(c, thresholdLines(rules, 'FLOOD'))).toBeGreaterThan(75)
    expect(yMax(c, [])).toBeGreaterThanOrEqual(1)
  })
})

describe('hourLabel', () => {
  it('shows Nepal clock time, with the day at midnight, in both languages', () => {
    expect(hourLabel(at('2026-12-19T08:15:00Z'), 'en')).toBe('14:00')
    expect(hourLabel(at('2026-12-18T18:15:00Z'), 'en')).toBe('19 Dec')
    expect(hourLabel(at('2026-12-18T18:15:00Z'), 'en', true)).toBe('19 Dec 00:00')
    expect(hourLabel(at('2026-12-19T08:15:00Z'), 'ne')).toBe('१४:००')
  })
})
