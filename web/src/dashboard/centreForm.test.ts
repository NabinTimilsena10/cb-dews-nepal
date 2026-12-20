import { describe, expect, it } from 'vitest'

import { wardsWithoutCentres } from '@/lib/geo'
import type { CentreFeature } from '@/lib/types'

import { centreServerField, emptyCentreForm, toCentreInput, validateCentreForm, type CentreFormValues } from './centreForm'

const NOW = new Date('2026-12-20T06:00:00Z') // 20 Dec 2026, Nepal time

function valid(changes: Partial<CentreFormValues> = {}): CentreFormValues {
  return {
    ...emptyCentreForm(),
    name_en: 'Test School', name_ne: 'परीक्षण विद्यालय', latitude: '28.2132', longitude: '83.9933', capacity: '120',
    source_name: 'Ward office (test)', verified_on: '2026-12-19',
    ...changes,
  }
}

function centre(id: number, ward: number | null, changes: Partial<CentreFeature['properties']> = {}): CentreFeature {
  return {
    id, type: 'Feature', geometry: { type: 'Point', coordinates: [83.99, 28.21] },
    properties: {
      name_en: `C${id}`, name_ne: `C${id}`, ward, capacity: 10, facilities: '', contact_phone: '', is_active: true,
      data_source: 'OFFICIAL', source_name: 'S', source_url: '', verified_on: '2026-12-19', ...changes,
    },
  }
}

describe('validateCentreForm', () => {
  it('accepts a complete verified centre', () => {
    expect(validateCentreForm(valid(), NOW)).toEqual({})
  })

  it('requires who verified a real centre and when', () => {
    expect(validateCentreForm(valid({ source_name: ' ', verified_on: '' }), NOW)).toEqual({
      source_name: 'required', verified_on: 'required',
    })
  })

  it('does not require them for an existing SIMULATED test centre', () => {
    expect(validateCentreForm(valid({ data_source: 'SIMULATED', source_name: '', verified_on: '' }), NOW)).toEqual({})
  })

  it('refuses a verification date in the future', () => {
    expect(validateCentreForm(valid({ verified_on: '2026-12-21' }), NOW)).toEqual({ verified_on: 'dateFuture' })
  })

  it('catches swapped or impossible coordinates', () => {
    expect(validateCentreForm(valid({ latitude: '83.99', longitude: '28.21' }), NOW)).toEqual({ latitude: 'outsideNepal' })
    expect(validateCentreForm(valid({ latitude: '91' }), NOW)).toEqual({ latitude: 'latitude' })
    expect(validateCentreForm(valid({ latitude: '28.21', longitude: '0' }), NOW)).toEqual({ latitude: 'outsideNepal' })
    expect(validateCentreForm(valid({ latitude: 'abc' }), NOW)).toEqual({ latitude: 'latitude' })
  })

  it('needs a whole, non-negative capacity and a proper link', () => {
    expect(validateCentreForm(valid({ capacity: '12.5' }), NOW)).toEqual({ capacity: 'capacity' })
    expect(validateCentreForm(valid({ capacity: '-1' }), NOW)).toEqual({ capacity: 'capacity' })
    expect(validateCentreForm(valid({ source_url: 'example.org' }), NOW)).toEqual({ source_url: 'url' })
  })
})

describe('toCentreInput', () => {
  it('sends a GeoJSON point in longitude, latitude order with trimmed text', () => {
    const input = toCentreInput(valid({ name_en: '  Test School ' }))
    expect(input.geometry).toEqual({ type: 'Point', coordinates: [83.9933, 28.2132] })
    expect(input.properties).toMatchObject({ name_en: 'Test School', capacity: 120, verified_on: '2026-12-19', data_source: 'OFFICIAL' })
  })

  it('maps a server error about the location to the latitude field', () => {
    expect(centreServerField('location')).toBe('latitude')
    expect(centreServerField('source_name')).toBe('source_name')
    expect(centreServerField('non_field_errors')).toBeNull()
  })
})

describe('wardsWithoutCentres', () => {
  const wards = [1, 2, 3].map((id) => ({ id, properties: { is_test: id === 3 } }))

  it('lists real wards without an open, verified centre; never test wards', () => {
    const centres = [centre(1, 1), centre(2, 2, { is_active: false })]
    expect(wardsWithoutCentres(wards, centres).map((w) => w.id)).toEqual([2])
  })

  it('does not count a SIMULATED centre as verified', () => {
    expect(wardsWithoutCentres(wards, [centre(1, 1, { data_source: 'SIMULATED' })]).map((w) => w.id)).toEqual([1, 2])
  })
})
