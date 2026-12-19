/** Map helpers kept apart from the page so they can be tested. */
import type { WardFeature } from './types'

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
