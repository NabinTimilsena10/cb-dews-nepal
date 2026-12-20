import { describe, expect, it } from 'vitest'

import i18n from '@/i18n'

import { duplicateOfError, reportConfirmationFor, reportWardName } from './reportConfirmations'
import type { ReportDetail } from './types'

function detail(overrides: Partial<ReportDetail['report']> = {}): ReportDetail {
  return {
    report: {
      id: 12, hazard_type: 'FLOOD', description: '', latitude: 28.2, longitude: 83.97, location_accuracy_m: 15, location_adjusted: false,
      ward: 1, ward_name_en: 'Demo Ward A', ward_name_ne: 'डेमो वडा A', in_pilot_area: true,
      observed_at: '2026-12-19T06:00:00Z', status: 'VERIFIED', is_simulated: false, is_test_run: false,
      reporter_name: 'Test', photo_count: 0, reviewed_at: null, review_note: '', reporter_message: '', duplicate_of: null, alert: null,
      created_at: '', updated_at: '',
      ...overrides,
    },
    photos: [],
    reporter: { id: 1, full_name: 'Test', role: 'CITIZEN', phone: '9800000098' },
    reviewed_by: null,
    duplicate_of: null,
    duplicates: [],
    duplicate_hints: [],
    alert: null,
    allowed_actions: ['create_alert'],
    duplicate_radius_m: 300,
    duplicate_window_hours: 6,
  }
}

const t = i18n.t.bind(i18n)

describe('report confirmations', () => {
  it('reject and duplicate need a note, with report wording', () => {
    for (const action of ['reject', 'duplicate'] as const) {
      const c = reportConfirmationFor(action, detail(), 'en', t)
      expect(c.needsReason).toBe(true)
      expect(c.reasonLabel).toBe('Note (required, staff only)')
      expect(c.reasonMissing).toBe('Write a note.')
    }
    expect(reportConfirmationFor('reject', detail(), 'en', t).danger).toBe(true)
  })

  it('start review and verify need no note; verify says what becomes public', () => {
    expect(reportConfirmationFor('start_review', detail(), 'en', t).needsReason).toBe(false)
    const verify = reportConfirmationFor('verify', detail(), 'en', t)
    expect(verify.needsReason).toBe(false)
    expect(verify.consequences[0]).toContain('without the name, phone, text or photos')
    expect(verify.consequences[1]).toBe('No alert is sent. You can create a draft alert afterwards.')
  })

  it('withdraw needs a note, is marked dangerous and says it leaves the public map', () => {
    const c = reportConfirmationFor('withdraw', detail(), 'en', t)
    expect(c.needsReason).toBe(true)
    expect(c.danger).toBe(true)
    expect(c.confirmLabel).toBe('Withdraw verification')
    expect(c.consequences[0]).toContain('leaves the public map at once')
    expect(c.consequences[1]).toContain('stays in the audit log')
  })

  it('verify no longer claims it can never be changed', () => {
    const verify = reportConfirmationFor('verify', detail(), 'en', t)
    expect(verify.consequences[2]).toContain('can the verification be withdrawn later')
  })

  it('create alert names the ward and the true source', () => {
    expect(reportConfirmationFor('create_alert', detail(), 'en', t).consequences[0]).toBe(
      'A DRAFT alert is made for Demo Ward A, with the source "Community report". Nothing is sent.',
    )
    expect(reportConfirmationFor('create_alert', detail({ is_simulated: true }), 'en', t).consequences[0]).toContain(
      '"Simulated (demo, not real)"',
    )
  })

  it('uses Nepali ward names in Nepali', () => {
    expect(reportWardName(detail().report, 'ne', t)).toBe('डेमो वडा A')
    expect(reportWardName(detail({ ward_name_en: null, ward_name_ne: null }).report, 'en', t)).toBe('Outside the pilot area')
  })
})

describe('duplicate of', () => {
  it('needs the number of another report', () => {
    expect(duplicateOfError('7', 12)).toBeNull()
    expect(duplicateOfError('', 12)).toBe('missing')
    expect(duplicateOfError('0', 12)).toBe('missing')
    expect(duplicateOfError('12', 12)).toBe('missing') // not itself
    expect(duplicateOfError('1.5', 12)).toBe('missing')
  })
})
