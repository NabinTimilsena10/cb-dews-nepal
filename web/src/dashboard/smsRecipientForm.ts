/**
 * The add / edit SMS recipient form, without React: the values, the checks and what is sent.
 * Kept separate so the rules can be unit tested. The backend checks everything again
 * (apps/notifications/serializers.py).
 */
import { toNepalInput } from './nepalTime'
import type { SmsRecipient, SmsRecipientInput } from './types'

export interface SmsRecipientFormValues {
  name: string
  phone: string
  language: 'ne' | 'en'
  wards: number[]
  role_note: string
  /** "2026-12-20" */
  consent_given_on: string
  is_test: boolean
}

export type SmsFormError = 'required' | 'phone' | 'phonePrefix' | 'wards' | 'consentFuture' | 'tooLong'
export type SmsFormErrors = Partial<Record<keyof SmsRecipientFormValues, SmsFormError>>

/** Today's date in Nepal, "2026-12-20" (whatever time zone the computer uses). */
export function nepalToday(now: Date = new Date()): string {
  return toNepalInput(now.toISOString()).slice(0, 10)
}

export function emptySmsForm(now: Date = new Date()): SmsRecipientFormValues {
  return { name: '', phone: '', language: 'ne', wards: [], role_note: '', consent_given_on: nepalToday(now), is_test: false }
}

export function formFromRecipient(r: SmsRecipient): SmsRecipientFormValues {
  return {
    name: r.name, phone: r.phone, language: r.language, wards: [...r.wards], role_note: r.role_note,
    consent_given_on: r.consent_given_on, is_test: r.is_test,
  }
}

/** "+977 980-0000201" -> "9800000201". Other text keeps its digits, so the check can refuse it. */
export function normalisePhone(value: string): string {
  const compact = value.replace(/[\s-]/g, '')
  const match = /^(?:\+977|00977|977)?(9\d{9})$/.exec(compact)
  return match ? match[1] : compact
}

export function validateSmsForm(values: SmsRecipientFormValues, now: Date = new Date()): SmsFormErrors {
  const errors: SmsFormErrors = {}
  if (!values.name.trim()) errors.name = 'required'
  else if (values.name.trim().length > 150) errors.name = 'tooLong'
  const phone = normalisePhone(values.phone)
  if (!phone) errors.phone = 'required'
  else if (!/^9\d{9}$/.test(phone)) errors.phone = 'phone'
  else if (!/^9[678]/.test(phone)) errors.phone = 'phonePrefix'
  if (values.wards.length === 0) errors.wards = 'wards'
  if (values.role_note.trim().length > 150) errors.role_note = 'tooLong'
  if (!/^\d{4}-\d{2}-\d{2}$/.test(values.consent_given_on)) errors.consent_given_on = 'required'
  else if (values.consent_given_on > nepalToday(now)) errors.consent_given_on = 'consentFuture'
  return errors
}

export function toSmsRecipientInput(values: SmsRecipientFormValues): SmsRecipientInput {
  return {
    name: values.name.trim(),
    phone: normalisePhone(values.phone),
    language: values.language,
    wards: values.wards,
    role_note: values.role_note.trim(),
    consent_given_on: values.consent_given_on,
    is_test: values.is_test,
  }
}

/** A server error's field name -> the form field it belongs to (null = show it above the form). */
export function smsServerField(field: string): keyof SmsRecipientFormValues | null {
  const known: string[] = Object.keys(emptySmsForm())
  return known.includes(field) ? (field as keyof SmsRecipientFormValues) : null
}
