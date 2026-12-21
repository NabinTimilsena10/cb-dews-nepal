import { describe, expect, it } from 'vitest'

import i18n from '@/i18n'

import { acknowledgeConfirmation, confirmationFor, reasonError } from './confirmations'
import type { AlertReview, IngestionRun } from './types'

function review(
  overrides: Partial<AlertReview['alert']> = {},
  devices = 3,
  wards = [{ id: 1, name_en: 'Demo Ward A', name_ne: 'डेमो वडा A' }],
  sms: Partial<AlertReview['target_sms']> = {},
): AlertReview {
  return {
    alert: {
      id: 7, title_en: 'T', title_ne: 'T', message_en: 'M', message_ne: 'M', instructions_en: 'I', instructions_ne: 'I',
      hazard: 'FLOOD', severity: 'HIGH', source_type: 'ADMIN', source_name: '', source_url: '', wards: wards.map((w) => w.id),
      published_at: null, expires_at: '2026-12-19T12:00:00Z', supersedes: null, is_active: false, status: 'APPROVED', is_test_run: false,
      created_by: 1, approved_by: 1, approved_at: null, cancelled_reason: '', created_at: '', updated_at: '',
      ...overrides,
    },
    wards,
    created_by: null,
    approved_by: null,
    allowed_actions: ['publish', 'cancel'],
    target_devices: { total: devices, by_ward: [] },
    target_sms: { total: 0, parts: 0, test_only: false, by_ward: [], preview: [], ...sms },
    deliveries: { PUSH: { QUEUED: 0, SENT: 0, FAILED: 0 }, SMS: { QUEUED: 0, SENT: 0, FAILED: 0 } },
    risk_assessments: [],
    superseded_by: [],
    source_reports: [],
  }
}

const t = i18n.t.bind(i18n)

describe('publish confirmation', () => {
  it('says how many phones (push) and SMS recipients (with SMS parts) in which wards it reaches', () => {
    const c = confirmationFor('publish', review({}, 3, undefined, { total: 2, parts: 3 }), 'en', t)
    expect(c.consequences[0]).toBe('This will send to 3 phones (push) and 2 SMS recipients (3 SMS parts) in Demo Ward A.')
    expect(c.needsReason).toBe(false)
  })

  it('uses the singular for one of each and lists every ward', () => {
    const wards = [
      { id: 1, name_en: 'Demo Ward A', name_ne: 'डेमो वडा A' },
      { id: 2, name_en: 'Demo Ward B', name_ne: 'डेमो वडा B' },
    ]
    const c = confirmationFor('publish', review({}, 1, wards, { total: 1, parts: 1 }), 'en', t)
    expect(c.consequences[0]).toBe('This will send to 1 phone (push) and 1 SMS recipient (1 SMS part) in Demo Ward A, Demo Ward B.')
  })

  it('shows zero SMS recipients when only phones are reached', () => {
    const c = confirmationFor('publish', review({}, 3), 'en', t)
    expect(c.consequences[0]).toBe('This will send to 3 phones (push) and 0 SMS recipients (0 SMS parts) in Demo Ward A.')
  })

  it('says honestly when nobody will get a push or an SMS', () => {
    const c = confirmationFor('publish', review({}, 0), 'en', t)
    expect(c.consequences[0]).toBe('No phone and no SMS recipient is registered for Demo Ward A, so nothing will be sent by push or SMS.')
  })

  it('says that a SIMULATED alert goes by SMS only to TEST recipients', () => {
    const c = confirmationFor('publish', review({ source_type: 'SIMULATED' }, 1, undefined, { total: 2, parts: 3, test_only: true }), 'en', t)
    expect(c.consequences[1]).toBe('SMS for this SIMULATED alert goes only to recipients marked TEST.')
  })


  it('mentions the expiry, and whether it is a demo or a real warning', () => {
    const real = confirmationFor('publish', review({ source_type: 'OFFICIAL' }), 'en', t)
    expect(real.consequences[1]).toContain('until 19 Dec 2026, 17:45') // 12:00 UTC = 17:45 Nepal time
    expect(real.consequences[2]).toContain('real warning')
    expect(real.danger).toBe(true)

    const demo = confirmationFor('publish', review({ source_type: 'SIMULATED' }), 'en', t)
    expect(demo.consequences[2]).toContain('DEMO – NOT REAL')
    expect(demo.danger).toBe(false)
  })

  it('in Nepali: Nepali ward names and Devanagari digits', async () => {
    await i18n.changeLanguage('ne')
    const c = confirmationFor('publish', review({}, 12, undefined, { total: 2, parts: 3 }), 'ne', i18n.t.bind(i18n))
    expect(c.consequences[0]).toBe('यसले डेमो वडा A मा १२ फोन (पुस) र २ SMS प्रापक (३ SMS भाग) लाई पठाउनेछ।')
  })
})

describe('approve and cancel confirmations', () => {
  it('approve: nothing is sent yet and the text is locked', () => {
    const c = confirmationFor('approve', review({ status: 'DRAFT' }), 'en', t)
    expect(c.consequences.join(' ')).toMatch(/Nothing is sent yet/)
    expect(c.consequences.join(' ')).toMatch(/can no longer be edited/)
    expect(c.needsReason).toBe(false)
  })

  it('cancel a published alert: it disappears from the website and app; a reason is required', () => {
    const c = confirmationFor('cancel', review({ status: 'PUBLISHED' }), 'en', t)
    expect(c.consequences[0]).toContain('disappears at once from the public website and the app for Demo Ward A')
    expect(c.needsReason).toBe(true)
    expect(c.danger).toBe(true)
  })

  it('cancel a draft: nothing was sent', () => {
    const c = confirmationFor('cancel', review({ status: 'DRAFT' }), 'en', t)
    expect(c.consequences[0]).toBe('It will never be sent. Nothing has been sent so far.')
  })

  it('the cancel reason must not be empty or only spaces', () => {
    expect(reasonError('')).toBe('required')
    expect(reasonError('   ')).toBe('required')
    expect(reasonError('Water level dropped')).toBeNull()
  })
})

describe('acknowledge a failed download', () => {
  const run: IngestionRun = {
    id: 94, source: 'MODELLED', status: 'FAILED', started_at: '2026-12-21T08:00:33Z', finished_at: null, records_saved: 0,
    error: 'Pokhara-9: network error', acknowledged_at: null, acknowledged_by: null, acknowledgement_note: '',
  }

  it('says it moves to "Reviewed problems", deletes nothing and fixes nothing; the note is optional', () => {
    const c = acknowledgeConfirmation(run, 'en', t)
    expect(c.title).toBe('Acknowledge the download problem of 21 Dec 2026, 13:45?')
    expect(c.consequences[0]).toContain('Reviewed problems')
    expect(c.consequences[1]).toContain('Nothing is deleted')
    expect(c.consequences[2]).toContain('does not fix anything')
    expect(c.needsReason && c.reasonOptional).toBe(true)
    expect(c.reasonLabel).toBe('Note (optional)')
    expect(c.danger).toBe(false)
  })

  it('in Nepali', async () => {
    await i18n.changeLanguage('ne')
    const c = acknowledgeConfirmation(run, 'ne', i18n.t.bind(i18n))
    expect(c.confirmLabel).toBe('समीक्षा भयो')
    expect(c.reasonLabel).toBe('टिप्पणी (ऐच्छिक)')
    expect(c.consequences[1]).toContain('केही पनि मेटिँदैन')
  })
})
