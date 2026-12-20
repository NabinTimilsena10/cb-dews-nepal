import { describe, expect, it } from 'vitest'

import { formatDate, formatDateTime, formatNumber, formatRelative } from '@/lib/format'

// 08:20 UTC = 14:05 in Nepal (UTC+5:45)
const AT = '2026-12-19T08:20:00Z'

describe('format', () => {
  it('shows Nepal time in English', () => {
    expect(formatDateTime(AT, 'en')).toBe('19 Dec 2026, 14:05')
  })

  it('shows Nepali month names and Devanagari digits, whatever the browser supports', () => {
    expect(formatDateTime(AT, 'ne')).toBe('१९ डिसेम्बर २०२६, १४:०५')
    expect(formatNumber(60.25, 'ne')).toBe('६०.३')
    expect(formatNumber(60, 'en')).toBe('60')
  })

  it('relative times in both languages', () => {
    const now = new Date('2026-12-19T08:25:00Z')
    expect(formatRelative(AT, 'en', now)).toBe('5 minutes ago')
    expect(formatRelative(AT, 'ne', now)).toBe('५ मिनेट अघि')
    expect(formatRelative('2026-12-19T11:25:00Z', 'ne', now)).toBe('३ घण्टापछि')
    expect(formatRelative(AT, 'ne', new Date('2026-12-19T08:20:20Z'))).toBe('अहिले भर्खर')
  })

  it('formats a plain calendar date without moving it to another day', () => {
    expect(formatDate('2026-12-20', 'en')).toBe('20 Dec 2026')
    expect(formatDate('2026-12-20', 'ne')).toBe('२० डिसेम्बर २०२६')
    expect(formatDate('2027-01-01', 'en')).toBe('1 Jan 2027')
  })
})
