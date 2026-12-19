import { describe, expect, it } from 'vitest'

import { combinedLevel, isUrgent } from '@/lib/risk'

describe('combinedLevel (one colour per ward on the map)', () => {
  it('takes the highest level', () => {
    expect(combinedLevel(['LOW', 'HIGH'])).toBe('HIGH')
    expect(combinedLevel(['MODERATE', 'CRITICAL'])).toBe('CRITICAL')
  })

  it('never shows LOW when one hazard is UNKNOWN', () => {
    expect(combinedLevel(['LOW', 'UNKNOWN'])).toBe('UNKNOWN')
  })

  it('a real warning level wins over UNKNOWN', () => {
    expect(combinedLevel(['UNKNOWN', 'MODERATE'])).toBe('MODERATE')
  })

  it('no assessments at all is UNKNOWN, not safe', () => {
    expect(combinedLevel([])).toBe('UNKNOWN')
  })
})

describe('isUrgent (status banner colour, alerts above risk)', () => {
  it('HIGH or CRITICAL risk is urgent', () => {
    expect(isUrgent('HIGH', 0)).toBe(true)
    expect(isUrgent('CRITICAL', 0)).toBe(true)
  })

  it('any active alert is urgent', () => {
    expect(isUrgent('LOW', 1)).toBe(true)
  })

  it('LOW, MODERATE or UNKNOWN with no alert is not urgent', () => {
    expect(isUrgent('LOW', 0)).toBe(false)
    expect(isUrgent('MODERATE', 0)).toBe(false)
    expect(isUrgent('UNKNOWN', 0)).toBe(false)
  })
})
