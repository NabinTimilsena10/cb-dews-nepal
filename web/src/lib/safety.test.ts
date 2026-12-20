import { describe, expect, it } from 'vitest'

import { distinctSources, guidelinesByPhase, hazardsWithGuidelines, splitContacts, telHref } from '@/lib/safety'
import { makeContact, makeGuideline } from '@/test/fixtures'

describe('safety helpers', () => {
  it('orders phases before -> during -> after, and each phase by its order', () => {
    const guidelines = [
      makeGuideline({ id: 1, phase: 'AFTER', order: 10 }),
      makeGuideline({ id: 2, phase: 'BEFORE', order: 20 }),
      makeGuideline({ id: 3, phase: 'DURING', order: 10 }),
      makeGuideline({ id: 4, phase: 'BEFORE', order: 10 }),
      makeGuideline({ id: 5, hazard: 'LANDSLIDE', phase: 'BEFORE' }),
    ]

    const phases = guidelinesByPhase(guidelines, 'FLOOD')

    expect(phases.map(([phase, items]) => [phase, items.map((g) => g.id)])).toEqual([
      ['BEFORE', [4, 2]],
      ['DURING', [3]],
      ['AFTER', [1]],
    ])
  })

  it('offers only hazards that have guidelines, flood and landslide first', () => {
    const guidelines = [makeGuideline({ hazard: 'GENERAL' }), makeGuideline({ hazard: 'LANDSLIDE' }), makeGuideline({ hazard: 'FLOOD' })]
    expect(hazardsWithGuidelines(guidelines)).toEqual(['FLOOD', 'LANDSLIDE', 'GENERAL'])
  })

  it('names each source once', () => {
    const a = { source_name: 'A', source_url: 'https://a.example' }
    expect(distinctSources([a, a, { source_name: 'B', source_url: '' }])).toEqual([
      { name: 'A', url: 'https://a.example' },
      { name: 'B', url: '' },
    ])
  })

  it('puts national numbers first and groups ward numbers by ward', () => {
    const contacts = [
      makeContact({ id: 1, phone: '102', display_order: 20 }),
      makeContact({ id: 2, phone: '061-111', ward: 1 }),
      makeContact({ id: 3, phone: '100', display_order: 10 }),
    ]

    const { national, byWard } = splitContacts(contacts)

    expect(national.map((c) => c.phone)).toEqual(['100', '102'])
    expect(byWard.get(1)?.map((c) => c.phone)).toEqual(['061-111'])
  })

  it('makes tel: links with digits only', () => {
    expect(telHref('100')).toBe('tel:100')
    expect(telHref('061-123 456')).toBe('tel:061123456')
    expect(telHref('+977 1 4200000')).toBe('tel:+97714200000')
  })
})
