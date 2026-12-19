import { describe, expect, it } from 'vitest'

import { emptyForm, formFromAlert, serverFieldName, toAlertInput, validateAlertForm, type AlertFormValues } from './alertForm'
import type { StaffAlert } from './types'

const NOW = new Date('2026-12-19T06:00:00Z') // 11:45 Nepal time

function filled(overrides: Partial<AlertFormValues> = {}): AlertFormValues {
  return {
    ...emptyForm(NOW),
    title_en: 'Flood watch', title_ne: 'बाढी सतर्कता',
    message_en: 'River rising.', message_ne: 'नदी बढ्दैछ।',
    instructions_en: 'Stay away from the river.', instructions_ne: 'नदीबाट टाढा रहनुहोस्।',
    wards: [1],
    ...overrides,
  }
}

describe('validateAlertForm', () => {
  it('a complete form has no errors', () => {
    expect(validateAlertForm(filled(), NOW)).toEqual({})
  })

  it('both languages are required for title, message and instructions', () => {
    const errors = validateAlertForm(filled({ title_ne: '  ', message_en: '', instructions_ne: '' }), NOW)
    expect(errors).toEqual({ title_ne: 'required', message_en: 'required', instructions_ne: 'required' })
  })

  it('OFFICIAL needs a source name and a link', () => {
    expect(validateAlertForm(filled({ source_type: 'OFFICIAL' }), NOW)).toEqual({ source_name: 'required', source_url: 'required' })
    expect(validateAlertForm(filled({ source_type: 'OFFICIAL', source_name: 'DHM', source_url: 'https://dhm.gov.np/x' }), NOW)).toEqual({})
  })

  it('a link must be a full http(s) address', () => {
    expect(validateAlertForm(filled({ source_url: 'dhm.gov.np' }), NOW).source_url).toBe('url')
    expect(validateAlertForm(filled({ source_url: 'javascript:alert(1)' }), NOW).source_url).toBe('url')
  })

  it('at least one ward', () => {
    expect(validateAlertForm(filled({ wards: [] }), NOW).wards).toBe('wards')
  })

  it('the expiry must be a valid time in the future (Nepal time)', () => {
    expect(validateAlertForm(filled({ expires_local: '' }), NOW).expires_local).toBe('expiryInvalid')
    expect(validateAlertForm(filled({ expires_local: '2026-12-19T11:45' }), NOW).expires_local).toBe('expiryPast') // exactly now
    expect(validateAlertForm(filled({ expires_local: '2026-12-19T11:46' }), NOW).expires_local).toBeUndefined()
  })

  it('titles are at most 200 characters', () => {
    expect(validateAlertForm(filled({ title_en: 'x'.repeat(201) }), NOW).title_en).toBe('tooLong')
  })
})

describe('converting', () => {
  it('new drafts start as ADMIN, 6 hours ahead, rounded to a quarter hour', () => {
    const form = emptyForm(NOW)
    expect(form.source_type).toBe('ADMIN')
    expect(form.expires_local).toBe('2026-12-19T17:45')
  })

  it('sends trimmed text and the expiry with the Nepal offset', () => {
    const input = toAlertInput(filled({ title_en: '  Flood watch  ', expires_local: '2026-12-19T18:30' }))
    expect(input.title_en).toBe('Flood watch')
    expect(input.expires_at).toBe('2026-12-19T18:30:00+05:45')
    expect(input).not.toHaveProperty('expires_local')
  })

  it('an existing alert fills the form in Nepal time', () => {
    const form = formFromAlert({ ...filled(), wards: [2], expires_at: '2026-12-19T12:45:00Z', hazard: 'FLOOD', severity: 'HIGH' } as unknown as StaffAlert)
    expect(form.expires_local).toBe('2026-12-19T18:30')
    expect(form.wards).toEqual([2])
  })

  it('maps server field names to form fields', () => {
    expect(serverFieldName('expires_at')).toBe('expires_local')
    expect(serverFieldName('title_ne')).toBe('title_ne')
    expect(serverFieldName('non_field_errors')).toBeNull()
  })
})
