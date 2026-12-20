/** Map helpers kept apart from the page so they can be tested. */
import type { CentreFeature, WardFeature } from './types'

/** [[south, west], [north, east]], the order Leaflet expects. */
export type Bounds = [[number, number], [number, number]]

/**
 * The box around all PILOT wards, used to zoom the map on load. Evacuation centres are not
 * included (one far away would zoom the wards out). If no ward is marked as pilot, all wards
 * are used; with no wards at all the answer is null.
 */
export function pilotWardBounds(wards: WardFeature[]): Bounds | null {
  const pilot = wards.filter((w) => w.properties.is_pilot)
  const points = (pilot.length > 0 ? pilot : wards).flatMap((w) => w.geometry.coordinates.flat(2))
  if (points.length === 0) return null
  const lngs = points.map(([lng]) => lng)
  const lats = points.map(([, lat]) => lat)
  return [
    [Math.min(...lats), Math.min(...lngs)],
    [Math.max(...lats), Math.max(...lngs)],
  ]
}

/**
 * The real wards that have no verified evacuation centre (active and not SIMULATED). Pages show
 * "No verified evacuation centres yet" for them: we never invent centres.
 */
export function wardsWithoutCentres<W extends { id?: number | string; properties: { is_test: boolean } }>(
  wards: W[],
  centres: CentreFeature[],
): W[] {
  const covered = new Set(
    centres.filter((c) => c.properties.is_active && c.properties.data_source !== 'SIMULATED').map((c) => c.properties.ward),
  )
  return wards.filter((w) => !w.properties.is_test && !covered.has(Number(w.id)))
}
