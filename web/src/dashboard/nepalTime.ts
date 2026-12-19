/**
 * The expiry field is typed in Nepal time (NPT, UTC+5:45, no daylight saving), whatever
 * time zone the computer is set to. <input type="datetime-local"> gives "2026-12-19T14:30"
 * without a zone, so these functions add and remove the +05:45 offset.
 */
const OFFSET_MS = (5 * 60 + 45) * 60_000

/** "2026-12-19T08:45:00Z" -> "2026-12-19T14:30" (the same moment on a clock in Nepal). */
export function toNepalInput(iso: string): string {
  return new Date(new Date(iso).getTime() + OFFSET_MS).toISOString().slice(0, 16)
}

/** "2026-12-19T14:30" (Nepal time) -> "2026-12-19T14:30:00+05:45"; null if not a valid value. */
export function fromNepalInput(value: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return null
  const iso = `${value}:00+05:45`
  return Number.isNaN(new Date(iso).getTime()) ? null : iso
}

/** Now plus `hours`, rounded up to the next quarter hour, as a Nepal-time input value. */
export function nepalInputFromNow(hours: number, now: Date = new Date()): string {
  const quarter = 15 * 60_000
  const time = Math.ceil((now.getTime() + hours * 3_600_000) / quarter) * quarter
  return toNepalInput(new Date(time).toISOString())
}

/** Nepal-time date "2026-12-19" -> ISO start of that day in Nepal. */
export function nepalDayStart(date: string): string | null {
  return /^\d{4}-\d{2}-\d{2}$/.test(date) ? `${date}T00:00:00+05:45` : null
}

/** The day after a Nepal-time date, as ISO start of day (for "until and including"). */
export function nepalDayAfter(date: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return null
  const next = new Date(`${date}T00:00:00Z`)
  next.setUTCDate(next.getUTCDate() + 1)
  return `${next.toISOString().slice(0, 10)}T00:00:00+05:45`
}
