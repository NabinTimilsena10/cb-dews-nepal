import { describe, expect, it } from 'vitest'

import i18n from '@/i18n'

import { confirmationFor, reasonError } from './confirmations'
import type { AlertReview } from './types'

function review(overrides: Partial<AlertReview['alert']> = {}, devices = 3, wards = [{ id: 1, name_en: 'Demo Ward A', name_ne: 'डेमो वडा A' }]): AlertReview {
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
    deliveries: { PUSH: { QUEUED: 0, SENT: 0, FAILED: 0 }, SMS: { QUEUED: 0, SENT: 0, FAILED: 0 } },
    risk_assessments: [],
    superseded_by: [],
    source_reports: [],
  }
}

const t = i18n.t.bind(i18n)

describe('publish confirmation', () => {
  it('says how many devices in which wards get a push', () => {
    const c = confirmationFor('publish', review({}, 3), 'en', t)
    expect(c.consequences[0]).toBe('This will send a push notification to 3 devices in Demo Ward A.')
    expect(c.needsReason).toBe(false)
  })

  it('uses the singular for one device and lists every ward', () => {
    const wards = [
      { id: 1, name_en: 'Demo Ward A', name_ne: 'डेमो वडा A' },
      { id: 2, name_en: 'Demo Ward B', name_ne: 'डेमो वडा B' },
    ]
    const c = confirmationFor('publish', review({}, 1, wards), 'en', t)
    expect(c.consequences[0]).toBe('This will send a push notification to 1 device in Demo Ward A, Demo Ward B.')
  })

  it('says honestly when no phone will get a push', () => {
    const c = confirmationFor('publish', review({}, 0), 'en', t)
    expect(c.consequences[0]).toBe('No phone is registered for Demo Ward A, so no push notification will be sent.')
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
    const c = confirmationFor('publish', review({}, 12), 'ne', i18n.t.bind(i18n))
    expect(c.consequences[0]).toBe('यसले डेमो वडा A का १२ उपकरणमा पुस सूचना पठाउनेछ।')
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
