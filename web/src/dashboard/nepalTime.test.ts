import { describe, expect, it } from 'vitest'

import { fromNepalInput, nepalDayAfter, nepalDayStart, nepalInputFromNow, toNepalInput } from './nepalTime'

describe('Nepal time for the expiry field', () => {
  it('shows a UTC moment on a Nepal clock (UTC+5:45)', () => {
    expect(toNepalInput('2026-12-19T08:45:00Z')).toBe('2026-12-19T14:30')
    expect(toNepalInput('2026-12-19T20:00:00Z')).toBe('2026-12-20T01:45') // the next day in Nepal
  })

  it('reads a typed Nepal time with the +05:45 offset', () => {
    expect(fromNepalInput('2026-12-19T14:30')).toBe('2026-12-19T14:30:00+05:45')
    expect(new Date(fromNepalInput('2026-12-19T14:30')!).toISOString()).toBe('2026-12-19T08:45:00.000Z')
    expect(fromNepalInput('')).toBeNull()
    expect(fromNepalInput('2026-13-45T99:00')).toBeNull()
  })

  it('round trip', () => {
    const value = '2027-01-01T00:15'
    expect(toNepalInput(fromNepalInput(value)!)).toBe(value)
  })

  it('suggests a time rounded up to the next quarter hour', () => {
    expect(nepalInputFromNow(1, new Date('2026-12-19T06:01:00Z'))).toBe('2026-12-19T13:00')
  })

  it('date filters cover whole Nepal days', () => {
    expect(nepalDayStart('2026-12-19')).toBe('2026-12-19T00:00:00+05:45')
    expect(nepalDayAfter('2026-12-31')).toBe('2027-01-01T00:00:00+05:45')
    expect(nepalDayStart('')).toBeNull()
  })
})
