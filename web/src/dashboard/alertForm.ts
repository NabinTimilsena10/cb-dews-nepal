/**
 * The create / edit draft form, without React: the values, the checks and what is sent.
 * Kept separate so the rules can be unit tested. The backend checks everything again.
 */
import type { AlertInput, StaffAlert } from './types'
import { fromNepalInput, nepalInputFromNow, toNepalInput } from './nepalTime'

export interface AlertFormValues {
  title_en: string
  title_ne: string
  message_en: string
  message_ne: string
  instructions_en: string
  instructions_ne: string
  hazard: string
  severity: string
  source_type: string
  source_name: string
  source_url: string
  wards: number[]
  /** Nepal time, "2026-12-19T14:30" */
  expires_local: string
}

/** Source types a person may choose. AUTO_THRESHOLD is set only by the threshold engine. */
export const SOURCE_TYPES_FOR_PEOPLE = ['ADMIN', 'OFFICIAL', 'COMMUNITY', 'SIMULATED'] as const
export const HAZARDS = ['FLOOD', 'LANDSLIDE', 'HEAVY_RAIN', 'OTHER'] as const
export const SEVERITIES = ['LOW', 'MODERATE', 'HIGH', 'CRITICAL'] as const

export const BILINGUAL_FIELDS = ['title', 'message', 'instructions'] as const
const MAX_TITLE = 200

export function emptyForm(now: Date = new Date()): AlertFormValues {
  return {
    title_en: '', title_ne: '', message_en: '', message_ne: '', instructions_en: '', instructions_ne: '',
    hazard: 'FLOOD', severity: 'MODERATE', source_type: 'ADMIN', source_name: '', source_url: '',
    wards: [], expires_local: nepalInputFromNow(6, now),
  }
}

export function formFromAlert(alert: StaffAlert): AlertFormValues {
  return {
    title_en: alert.title_en, title_ne: alert.title_ne,
    message_en: alert.message_en, message_ne: alert.message_ne,
    instructions_en: alert.instructions_en, instructions_ne: alert.instructions_ne,
    hazard: alert.hazard, severity: alert.severity, source_type: alert.source_type,
    source_name: alert.source_name, source_url: alert.source_url,
    wards: [...alert.wards], expires_local: toNepalInput(alert.expires_at),
  }
}

/** Error codes per field; the page turns them into words (dashboard.form.errors.*). */
export type FormError = 'required' | 'tooLong' | 'url' | 'wards' | 'expiryInvalid' | 'expiryPast'
export type FormErrors = Partial<Record<keyof AlertFormValues, FormError>>

export function validateAlertForm(values: AlertFormValues, now: Date = new Date()): FormErrors {
  const errors: FormErrors = {}
  for (const field of BILINGUAL_FIELDS) {
    for (const language of ['en', 'ne'] as const) {
      const key = `${field}_${language}` as const
      if (!values[key].trim()) errors[key] = 'required'
      else if (field === 'title' && values[key].trim().length > MAX_TITLE) errors[key] = 'tooLong'
    }
  }
  if (values.source_type === 'OFFICIAL') {
    if (!values.source_name.trim()) errors.source_name = 'required'
    if (!values.source_url.trim()) errors.source_url = 'required'
  }
  if (values.source_url.trim() && !isHttpUrl(values.source_url.trim())) errors.source_url = 'url'
  if (values.wards.length === 0) errors.wards = 'wards'
  const expires = fromNepalInput(values.expires_local)
  if (!expires) errors.expires_local = 'expiryInvalid'
  else if (new Date(expires).getTime() <= now.getTime()) errors.expires_local = 'expiryPast'
  return errors
}

function isHttpUrl(text: string): boolean {
  try {
    const url = new URL(text)
    return url.protocol === 'http:' || url.protocol === 'https:'
  } catch {
    return false
  }
}

export function toAlertInput(values: AlertFormValues): AlertInput {
  const { expires_local, ...rest } = values
  const trimmed = Object.fromEntries(
    Object.entries(rest).map(([key, value]) => [key, typeof value === 'string' ? value.trim() : value]),
  ) as Omit<AlertInput, 'expires_at'>
  return { ...trimmed, expires_at: fromNepalInput(expires_local)! }
}

/** Server field names that the form shows next to a field (expires_at -> the expiry input). */
export function serverFieldName(field: string): keyof AlertFormValues | null {
  if (field === 'expires_at') return 'expires_local'
  const known: string[] = Object.keys(emptyForm())
  return known.includes(field) ? (field as keyof AlertFormValues) : null
}
