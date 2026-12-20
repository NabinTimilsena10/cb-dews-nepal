/**
 * Dates and numbers in the chosen language, always in Nepal time (UTC+5:45).
 *
 * Nepali is built here by hand (Devanagari digits, Nepali month names, "५ मिनेट अघि")
 * instead of Intl's "ne-NP" locale, because some browsers ship without full Nepali data
 * and then show things like "2026 M12 19" or "-5 min". English uses Intl (always complete).
 * Dates use the Gregorian calendar (the same dates as the API and the mobile app).
 */
import type { Language } from '@/i18n'

const NEPAL_TZ = 'Asia/Kathmandu'

const DEVANAGARI_DIGITS = '०१२३४५६७८९'
const NE_MONTHS = [
  'जनवरी', 'फेब्रुअरी', 'मार्च', 'अप्रिल', 'मे', 'जुन',
  'जुलाई', 'अगस्ट', 'सेप्टेम्बर', 'अक्टोबर', 'नोभेम्बर', 'डिसेम्बर',
]
const NE_UNITS = { day: 'दिन', hour: 'घण्टा', minute: 'मिनेट' } as const

/** "2026-12-19 14:05" -> "२०२६-१२-१९ १४:०५" */
export function toDevanagariDigits(text: string): string {
  return text.replace(/[0-9]/g, (digit) => DEVANAGARI_DIGITS[Number(digit)])
}

/** Year, month, day, hour and minute of the moment, as seen on a clock in Nepal. */
function nepalClock(iso: string) {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: NEPAL_TZ,
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(new Date(iso))
  const part = (type: Intl.DateTimeFormatPartTypes) => parts.find((p) => p.type === type)!.value
  return { year: part('year'), month: Number(part('month')), day: part('day'), hour: part('hour'), minute: part('minute') }
}

/** e.g. "19 Dec 2026, 14:05" or "१९ डिसेम्बर २०२६, १४:०५" */
export function formatDateTime(iso: string, language: Language): string {
  if (language === 'ne') {
    const c = nepalClock(iso)
    return toDevanagariDigits(`${c.day} ${NE_MONTHS[c.month - 1]} ${c.year}, ${c.hour}:${c.minute}`)
  }
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: NEPAL_TZ,
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).format(new Date(iso))
}

/** A calendar date from the API ("2026-12-20") -> "20 Dec 2026" or "२० डिसेम्बर २०२६".
 * Read as a plain date, so no time zone can move it to the day before. */
export function formatDate(date: string, language: Language): string {
  const [year, month, day] = date.split('-').map(Number)
  if (language === 'ne') return toDevanagariDigits(`${day} ${NE_MONTHS[month - 1]} ${year}`)
  return new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' }).format(
    new Date(Date.UTC(year, month - 1, day)),
  )
}

/** e.g. "5 minutes ago" / "५ मिनेट अघि", "in 3 hours" / "३ घण्टापछि" */
export function formatRelative(iso: string, language: Language, now: Date = new Date()): string {
  const seconds = (new Date(iso).getTime() - now.getTime()) / 1000
  const units: [keyof typeof NE_UNITS, number][] = [
    ['day', 86_400],
    ['hour', 3_600],
    ['minute', 60],
  ]
  for (const [unit, size] of units) {
    if (Math.abs(seconds) < size) continue
    const amount = Math.round(seconds / size)
    if (language === 'en') return new Intl.RelativeTimeFormat('en-GB', { numeric: 'auto' }).format(amount, unit)
    const count = toDevanagariDigits(String(Math.abs(amount)))
    return amount < 0 ? `${count} ${NE_UNITS[unit]} अघि` : `${count} ${NE_UNITS[unit]}पछि`
  }
  return language === 'ne' ? 'अहिले भर्खर' : 'just now'
}

/** Numbers with Devanagari digits in Nepali, e.g. 12.5 -> "१२.५" */
export function formatNumber(value: number, language: Language): string {
  const text = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1, useGrouping: false }).format(value)
  return language === 'ne' ? toDevanagariDigits(text) : text
}

export function isOlderThan(iso: string, minutes: number, now: Date = new Date()): boolean {
  return now.getTime() - new Date(iso).getTime() > minutes * 60_000
}
