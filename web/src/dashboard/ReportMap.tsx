import 'leaflet/dist/leaflet.css'

import L from 'leaflet'
import { useTranslation } from 'react-i18next'
import { Circle, CircleMarker, MapContainer, Polygon, Popup, TileLayer, Tooltip } from 'react-leaflet'
import { Link } from 'react-router'

import { HazardLabel } from '@/components/HazardLabel'
import { localized, useLanguage } from '@/i18n'
import { formatDateTime } from '@/lib/format'
import { pilotWardBounds } from '@/lib/geo'
import type { WardFeature } from '@/lib/types'

import { ReportStatusBadge, STATUS_MARKER } from './ReportStatusBadge'
import type { StaffReport } from './types'

type MapReport = Pick<StaffReport, 'id' | 'latitude' | 'longitude' | 'status' | 'hazard_type' | 'observed_at' | 'location_accuracy_m'>

/**
 * A small staff map of citizen reports: pilot ward outlines and one dot per report, coloured by
 * status. With `focus` (the detail page) it shows that one report with its GPS accuracy circle.
 * The list next to it shows the same information as text.
 */
export function ReportMap({
  reports,
  wards,
  focus,
  label,
  className,
}: {
  reports: MapReport[]
  wards: WardFeature[]
  focus?: MapReport
  label: string
  className?: string
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const bounds = mapBounds(wards, reports, focus)

  return (
    <MapContainer bounds={bounds} boundsOptions={{ padding: [24, 24], maxZoom: 17 }} zoomSnap={0.25} className={className} aria-label={label}>
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        maxZoom={19}
        className="map-tiles-muted"
      />
      {wards.map((ward) => (
        <Polygon
          key={ward.id}
          positions={ward.geometry.coordinates.map((polygon) => polygon.map((ring) => ring.map(([lng, lat]): L.LatLngTuple => [lat, lng])))}
          pathOptions={{ color: '#0d47a1', weight: 2, fillOpacity: 0.04, dashArray: '6 4' }}
          interactive={false}
        >
          <Tooltip sticky>{localized(ward.properties, 'name', language)}</Tooltip>
        </Polygon>
      ))}
      {focus?.location_accuracy_m ? (
        <Circle
          center={[focus.latitude, focus.longitude]}
          radius={focus.location_accuracy_m}
          pathOptions={{ color: STATUS_MARKER[focus.status].stroke, weight: 1.5, fillOpacity: 0.12 }}
          interactive={false}
        />
      ) : null}
      {(focus ? [focus] : reports).map((report) => {
        const colour = STATUS_MARKER[report.status]
        return (
          <CircleMarker
            key={report.id}
            center={[report.latitude, report.longitude]}
            radius={report.status === 'SUBMITTED' ? 10 : 8}
            pathOptions={{ color: colour.stroke, weight: report.status === 'SUBMITTED' ? 3 : 2, fillColor: colour.fill, fillOpacity: 0.9 }}
          >
            {!focus && (
              <Popup>
                <div className="flex flex-col gap-1.5">
                  <Link to={`/dashboard/reports/${report.id}`} className="font-bold">
                    {t('dashboard.reports.open', { id: report.id })}
                  </Link>
                  <span className="flex flex-wrap items-center gap-2">
                    <ReportStatusBadge status={report.status} className="text-xs" />
                    <HazardLabel hazard={report.hazard_type} className="text-sm" />
                  </span>
                  <span className="text-muted-foreground">{formatDateTime(report.observed_at, language)}</span>
                </div>
              </Popup>
            )}
          </CircleMarker>
        )
      })}
    </MapContainer>
  )
}

/** Zoom to the pilot wards and every report near them. A report far outside (e.g. 50 km away)
 * is left out of the list map's zoom, so the wards stay readable (the list still shows it).
 * The detail map zooms to its report (with the ward outline around it if it is close). */
function mapBounds(wards: WardFeature[], reports: MapReport[], focus?: MapReport): L.LatLngBounds {
  const wardBox = pilotWardBounds(wards)
  const box = L.latLngBounds(wardBox ?? POKHARA)
  const near = box.pad(2)
  if (focus) {
    // Close enough to see the accuracy circle and the streets around it: at least 300 m across,
    // more when the GPS was inaccurate.
    const point = L.latLng(focus.latitude, focus.longitude)
    return point.toBounds(Math.max(300, (focus.location_accuracy_m ?? 0) * 4))
  }
  reports.filter((r) => near.contains([r.latitude, r.longitude])).forEach((r) => box.extend([r.latitude, r.longitude]))
  return box
}

const POKHARA: [[number, number], [number, number]] = [
  [28.19, 83.95],
  [28.24, 84.01],
]

/** How many reports the map leaves out because they are far from the pilot wards. */
// eslint-disable-next-line react-refresh/only-export-components -- used by the list page
export function reportsOffMap(wards: WardFeature[], reports: MapReport[]): number {
  const wardBox = pilotWardBounds(wards)
  if (!wardBox) return 0
  const near = L.latLngBounds(wardBox).pad(2)
  return reports.filter((r) => !near.contains([r.latitude, r.longitude])).length
}
