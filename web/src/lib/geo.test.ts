import { describe, expect, it } from 'vitest'

import { pilotWardBounds } from '@/lib/geo'
import type { WardFeature } from '@/lib/types'

function ward(id: number, isPilot: boolean, [w, s, e, n]: number[]): WardFeature {
  return {
    id,
    type: 'Feature',
    geometry: { type: 'MultiPolygon', coordinates: [[[[w, s], [e, s], [e, n], [w, n], [w, s]]]] },
    properties: { name_en: `W${id}`, name_ne: `W${id}`, ward_number: id, municipality: 'Test', is_pilot: isPilot, is_test: false, data_source: 'SIMULATED', source_name: '', source_url: '', licence: '' },
  }
}

describe('pilotWardBounds', () => {
  it('covers every pilot ward, as [[south, west], [north, east]]', () => {
    const wards = [ward(1, true, [83.97, 28.2, 83.98, 28.21]), ward(2, true, [83.985, 28.215, 83.995, 28.225])]
    expect(pilotWardBounds(wards)).toEqual([
      [28.2, 83.97],
      [28.225, 83.995],
    ])
  })

  it('ignores wards that are not in the pilot', () => {
    const wards = [ward(1, true, [83.97, 28.2, 83.98, 28.21]), ward(3, false, [84.5, 28.5, 84.6, 28.6])]
    expect(pilotWardBounds(wards)).toEqual([
      [28.2, 83.97],
      [28.21, 83.98],
    ])
  })

  it('no wards: null (the page then shows Pokhara)', () => {
    expect(pilotWardBounds([])).toBeNull()
  })
})
