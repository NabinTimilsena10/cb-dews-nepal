import { describe, expect, it } from 'vitest'

import { emptySmsForm, nepalToday, normalisePhone, smsServerField, toSmsRecipientInput, validateSmsForm, type SmsRecipientFormValues } from './smsRecipientForm'

// 20 Dec 2026, 20:00 UTC = 21 Dec 2026, 01:45 in Nepal.
const NOW = new Date('2026-12-20T20:00:00Z')

function form(changes: Partial<SmsRecipientFormValues> = {}): SmsRecipientFormValues {
  return { ...emptySmsForm(NOW), name: 'Test Coordinator', phone: '9800000301', wards: [1], ...changes }
}

describe('SMS recipient form', () => {
  it('uses today in Nepal, not in UTC', () => {
    expect(nepalToday(NOW)).toBe('2026-12-21')
    expect(emptySmsForm(NOW).consent_given_on).toBe('2026-12-21')
  })

  it('accepts a complete form', () => {
    expect(validateSmsForm(form(), NOW)).toEqual({})
  })

  it('removes +977, spaces and dashes from the number', () => {
    expect(normalisePhone('+977 980-0000301')).toBe('9800000301')
    expect(normalisePhone('00977 9800000301')).toBe('9800000301')
    expect(toSmsRecipientInput(form({ phone: '+977 980 000 0301', name: '  A  ' }))).toMatchObject({ phone: '9800000301', name: 'A' })
  })

  it.each([
    ['', 'required'],
    ['98000003', 'phone'],
    ['01-4200000', 'phone'],
    ['9500000301', 'phonePrefix'],
  ])('refuses the number "%s" (%s)', (phone, error) => {
    expect(validateSmsForm(form({ phone }), NOW).phone).toBe(error)
  })

  it('needs a name, a ward and a consent date that is not in the future', () => {
    const errors = validateSmsForm(form({ name: '  ', wards: [], consent_given_on: '' }), NOW)
    expect(errors).toEqual({ name: 'required', wards: 'wards', consent_given_on: 'required' })
    expect(validateSmsForm(form({ consent_given_on: '2026-12-22' }), NOW).consent_given_on).toBe('consentFuture')
    expect(validateSmsForm(form({ consent_given_on: '2026-12-21' }), NOW).consent_given_on).toBeUndefined()
  })

  it('maps server errors to form fields', () => {
    expect(smsServerField('phone')).toBe('phone')
    expect(smsServerField('non_field_errors')).toBeNull()
  })
})
