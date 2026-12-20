import 'leaflet/dist/leaflet.css'

import L from 'leaflet'
import { Fragment } from 'react'
import { House, MessageSquareWarning, Phone, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { MapContainer, Marker, Polygon, Popup, TileLayer, Tooltip } from 'react-leaflet'

import { BoundarySource } from '@/components/BoundarySource'
import { DemoBadge } from '@/components/DemoBadge'
import { HazardLabel } from '@/components/HazardLabel'
import { SeverityBadge } from '@/components/SeverityBadge'
import { EmptyState, ErrorState, LoadingRegion } from '@/components/States'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { formatDate, formatDateTime, formatNumber } from '@/lib/format'
import { pilotWardBounds, wardsWithoutCentres } from '@/lib/geo'
import { useCurrentRisk, useEvacuationCentres, useVerifiedReports, useWards } from '@/lib/queries'
import { combinedLevel, riskByWard } from '@/lib/risk'
import { LEVELS_FOR_LEGEND, SEVERITY_STYLES } from '@/lib/severity'
import type { CentreFeature, Level, RiskAssessment, VerifiedReportFeature, WardFeature } from '@/lib/types'

/** /map — pilot wards coloured by current risk, evacuation centres, and citizen reports that an
 * authority has verified (last 48 hours). The reports layer is extra: if it fails to load, the
 * rest of the map is still shown. */
export default function MapPage() {
  const { t } = useTranslation()
  const wards = useWards()
  const centres = useEvacuationCentres()
  const risk = useCurrentRisk()
  const reports = useVerifiedReports()

  const failed = [wards, centres, risk].find((query) => query.isError)
  const loading = wards.isPending || centres.isPending || risk.isPending

  const hasDemo =
    wards.data?.features.some((w) => w.properties.data_source === 'SIMULATED') ||
    centres.data?.features.some((c) => c.properties.data_source === 'SIMULATED')

  return (
    <div className="flex flex-col gap-4">
      <title>{`${t('map.title')} · ${t('app.name')}`}</title>
      <div className="flex flex-col gap-1">
        <h1>{t('map.title')}</h1>
        <p className="text-muted-foreground">{t('map.intro')}</p>
      </div>
      {hasDemo && (
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <DemoBadge />
          {t('map.demoBoundaries')}
        </p>
      )}

      {failed ? (
        <ErrorState
          message={t('map.loadError')}
          error={failed.error}
          onRetry={() => [wards, centres, risk].forEach((query) => void query.refetch())}
        />
      ) : loading ? (
        <LoadingRegion className="grid gap-4 lg:grid-cols-[1fr_20rem]">
          <Skeleton className="h-[60vh] min-h-80" />
          <Skeleton className="h-80" />
        </LoadingRegion>
      ) : (
        <MapWithPanels
          wards={wards.data!.features}
          centres={centres.data!.features}
          risk={riskByWard(risk.data!.results)}
          reports={reports.data?.features ?? []}
          reportHours={reports.data?.hours ?? 48}
        />
      )}
    </div>
  )
}

function MapWithPanels({
  wards,
  centres,
  risk,
  reports,
  reportHours,
}: {
  wards: WardFeature[]
  centres: CentreFeature[]
  risk: Map<number, RiskAssessment[]>
  reports: VerifiedReportFeature[]
  reportHours: number
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const levelOf = (ward: WardFeature): Level => combinedLevel((risk.get(ward.id) ?? []).map((a) => a.level))
  const noCentres = new Set(wardsWithoutCentres(wards, centres).map((w) => w.id))

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
      <div className="h-[60vh] min-h-80 overflow-hidden rounded-lg border border-border shadow-sm lg:h-[70vh]">
        <RiskMap wards={wards} centres={centres} risk={risk} levelOf={levelOf} reports={reports} noCentres={noCentres} />
      </div>

      <div className="flex flex-col gap-4">
        <Legend />

        {/* The same information as text, for screen readers and keyboard users. */}
        <Card className="gap-3">
          <h2 className="text-lg">{t('map.wardList')}</h2>
          <ul className="flex flex-col gap-3">
            {wards.map((ward) => (
              <li key={ward.id} className="flex flex-col gap-1.5">
                <span className="flex flex-wrap items-center gap-2 font-semibold">
                  {localized(ward.properties, 'name', language)}
                  {ward.properties.data_source === 'SIMULATED' && <DemoBadge className="text-xs" />}
                </span>
                <SeverityBadge level={levelOf(ward)} />
                {noCentres.has(ward.id) && (
                  <span className="text-sm text-muted-foreground" data-testid="ward-no-centres">{t('map.wardNoCentres')}</span>
                )}
              </li>
            ))}
          </ul>
          <BoundarySource wards={wards} />
        </Card>

        <Card className="gap-3" data-testid="verified-reports">
          <h2 className="text-lg">{t('map.verifiedList', { hours: formatNumber(reportHours, language) })}</h2>
          {reports.length === 0 ? (
            <EmptyState>{t('map.noVerified', { hours: formatNumber(reportHours, language) })}</EmptyState>
          ) : (
            <ul className="flex flex-col gap-3">
              {reports.map((report) => (
                <li key={report.id}>
                  <ReportDetails report={report} wardName={report.properties.ward ? wardNameOf(wards, report.properties.ward, language) : undefined} />
                </li>
              ))}
            </ul>
          )}
          <p className="text-xs text-muted-foreground">{t('map.reportNote')}</p>
        </Card>

        <Card className="gap-3">
          <h2 className="text-lg">{t('map.centreList')}</h2>
          {centres.length === 0 ? (
            <EmptyState>{t('map.noCentres')}</EmptyState>
          ) : (
            <ul className="flex flex-col gap-3">
              {centres.map((centre) => (
                <li key={centre.id}>
                  <CentreDetails centre={centre} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  )
}

function RiskMap({
  wards,
  centres,
  risk,
  levelOf,
  reports,
  noCentres,
}: {
  wards: WardFeature[]
  centres: CentreFeature[]
  risk: Map<number, RiskAssessment[]>
  levelOf: (ward: WardFeature) => Level
  reports: VerifiedReportFeature[]
  noCentres: Set<number>
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()

  const wardNames = new Map(wards.map((w) => [w.id, localized(w.properties, 'name', language)]))

  // On load, zoom to all pilot wards (Pokhara if there are none). The padding keeps the labels
  // above each ward, and the parts of labels wider than a ward, inside the map.
  const bounds = pilotWardBounds(wards) ?? POKHARA

  return (
    <MapContainer
      bounds={bounds}
      boundsOptions={FIT_PADDING}
      // Quarter zoom steps, so the wards fill the map on every screen size (the +/- buttons still
      // zoom one whole step).
      zoomSnap={0.25}
      className="size-full"
      aria-label={t('map.label')}
    >
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        maxZoom={19}
        // Greyed out by CSS (index.css) so the map's own red hospital icons do not look like CRITICAL.
        className="map-tiles-muted"
      />

      {wards.map((ward) => {
        const level = levelOf(ward)
        const style = SEVERITY_STYLES[level]
        const Icon = style.icon
        const name = localized(ward.properties, 'name', language)
        const positions = ward.geometry.coordinates.map((polygon) =>
          polygon.map((ring) => ring.map(([lng, lat]): L.LatLngTuple => [lat, lng])),
        )
        // The label sits just above the ward's top edge, so it never covers an evacuation centre inside.
        const box = L.latLngBounds(positions.flat(2))
        return (
          <Fragment key={`${ward.id}-${level}`}>
            <Polygon
              // Leaflet keeps the first style it gets: the key above redraws the ward when the level changes.
              positions={positions}
              pathOptions={{
                color: style.stroke,
                weight: 2,
                opacity: 1,
                fillColor: style.hex,
                fillOpacity: 0.25,
                // UNKNOWN also gets a dashed outline, so it differs from LOW by more than colour.
                dashArray: level === 'UNKNOWN' ? '8 6' : undefined,
              }}
            >
              <Popup>
                <WardPopup ward={ward} level={level} assessments={risk.get(ward.id) ?? []} hasNoCentres={noCentres.has(ward.id)} />
              </Popup>
            </Polygon>
            {/* An invisible, non-clickable point that only carries the label. */}
            <Marker
              position={[box.getNorth(), box.getCenter().lng]}
              icon={LABEL_ANCHOR}
              interactive={false}
              keyboard={false}
            >
              <Tooltip permanent direction="top" offset={[0, -2]} className="ward-label">
                <span className="flex items-center gap-1 font-semibold">
                  <Icon aria-hidden="true" className="size-4" style={{ color: style.stroke }} />
                  {name}: {t(`level.${level}`)}
                </span>
              </Tooltip>
            </Marker>
          </Fragment>
        )
      })}

      {centres.map((centre) => (
        <Marker
          key={centre.id}
          position={[centre.geometry.coordinates[1], centre.geometry.coordinates[0]]}
          icon={CENTRE_ICON}
          title={`${t('map.evacuationCentre')}: ${localized(centre.properties, 'name', language)}`}
          alt={t('map.evacuationCentre')}
        >
          <Popup minWidth={220} maxWidth={280}>
            <CentrePopup centre={centre} wardName={centre.properties.ward ? wardNames.get(centre.properties.ward) : undefined} />
          </Popup>
        </Marker>
      ))}

      {reports.map((report) => (
        <Marker
          key={`report-${report.id}`}
          position={[report.geometry.coordinates[1], report.geometry.coordinates[0]]}
          icon={REPORT_ICON}
          title={`${t('map.verifiedReport')}: ${t(`hazard.${report.properties.hazard_type}`)}`}
          alt={t('map.verifiedReport')}
        >
          <Popup minWidth={220} maxWidth={280}>
            <div className="flex flex-col gap-2 pe-3">
              <p className="!m-0 flex items-center gap-2 text-xs font-bold tracking-wide text-slate-800 uppercase">
                <span aria-hidden="true" className="grid size-6 shrink-0 place-items-center rounded-md bg-slate-800 text-white">
                  <MessageSquareWarning className="size-3.5" />
                </span>
                {t('map.verifiedReport')}
              </p>
              <ReportDetails
                report={report}
                wardName={report.properties.ward ? wardNames.get(report.properties.ward) : undefined}
              />
            </div>
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  )
}

function WardPopup({
  ward,
  level,
  assessments,
  hasNoCentres,
}: {
  ward: WardFeature
  level: Level
  assessments: RiskAssessment[]
  hasNoCentres: boolean
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  return (
    <div className="flex min-w-48 flex-col gap-2">
      <p className="!m-0 text-base font-bold">{localized(ward.properties, 'name', language)}</p>
      <p className="!m-0 text-muted-foreground">
        {ward.properties.municipality} · {t('map.ward', { number: formatNumber(ward.properties.ward_number, language) })}
      </p>
      {ward.properties.data_source === 'SIMULATED' && <DemoBadge />}
      <SeverityBadge level={level} />
      <ul className="!m-0 flex flex-col gap-1 !p-0">
        {assessments.map((a) => (
          <li key={a.hazard} className="flex items-center justify-between gap-3">
            <HazardLabel hazard={a.hazard} />
            <SeverityBadge level={a.level} className="text-xs" />
          </li>
        ))}
      </ul>
      {hasNoCentres && <p className="!m-0 text-sm text-muted-foreground">{t('map.wardNoCentres')}</p>}
      <BoundarySource wards={[ward]} />
    </div>
  )
}

function CentrePopup({ centre, wardName }: { centre: CentreFeature; wardName?: string }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-2 pe-3">
      <p className="!m-0 flex items-center gap-2 text-xs font-bold tracking-wide text-brand uppercase">
        <span aria-hidden="true" className="grid size-6 shrink-0 place-items-center rounded-full bg-brand text-white">
          <House className="size-3.5" />
        </span>
        {t('map.evacuationCentre')}
      </p>
      <CentreDetails centre={centre} large />
      {wardName && <p className="!m-0 text-sm text-muted-foreground">{t('map.inWard', { ward: wardName })}</p>}
    </div>
  )
}

function CentreDetails({ centre, large = false }: { centre: CentreFeature; large?: boolean }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const c = centre.properties
  return (
    <div className="flex flex-col gap-1 text-sm">
      {large ? (
        <p className="!m-0 text-base leading-snug font-bold">{localized(c, 'name', language)}</p>
      ) : (
        <p className="!m-0 flex items-start gap-1.5 font-semibold">
          <House aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-brand" />
          {localized(c, 'name', language)}
        </p>
      )}
      {c.data_source === 'SIMULATED' && <DemoBadge className="text-xs" />}
      {c.data_source !== 'SIMULATED' && c.source_name && (
        <p className="!m-0 text-muted-foreground">
          {t('map.verifiedBy', { source: c.source_name, date: c.verified_on ? formatDate(c.verified_on, language) : '–' })}
        </p>
      )}
      <p className="!m-0 flex items-center gap-1.5 text-muted-foreground">
        <Users aria-hidden="true" className="size-4 shrink-0" />
        {t('map.capacity', { people: formatNumber(c.capacity, language) })}
      </p>
      {c.facilities && <p className="!m-0 text-muted-foreground">{c.facilities}</p>}
      {c.contact_phone && (
        <p className="!m-0 flex items-center gap-1.5">
          <Phone aria-hidden="true" className="size-4 shrink-0" />
          <span className="sr-only">{t('map.phone')}:</span>
          <a href={`tel:${c.contact_phone}`}>{c.contact_phone}</a>
        </p>
      )}
    </div>
  )
}

function wardNameOf(wards: WardFeature[], id: number, language: 'en' | 'ne'): string | undefined {
  const ward = wards.find((w) => w.id === id)
  return ward ? localized(ward.properties, 'name', language) : undefined
}

/** A verified citizen report: hazard, when it was seen and verified. Never who sent it. */
function ReportDetails({ report, wardName }: { report: VerifiedReportFeature; wardName?: string }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const p = report.properties
  return (
    <div className="flex flex-col gap-1 text-sm">
      <HazardLabel hazard={p.hazard_type} className="font-semibold" />
      {p.is_simulated && <DemoBadge className="text-xs" />}
      <p className="!m-0 text-muted-foreground">{t('map.seen', { time: formatDateTime(p.observed_at, language) })}</p>
      {p.verified_at && <p className="!m-0 text-muted-foreground">{t('map.verifiedAt', { time: formatDateTime(p.verified_at, language) })}</p>}
      {wardName && <p className="!m-0 text-muted-foreground">{t('map.inWard', { ward: wardName })}</p>}
    </div>
  )
}

function Legend() {
  const { t } = useTranslation()
  return (
    <Card className="gap-3">
      <h2 className="text-lg">{t('map.legend')}</h2>
      <ul className="flex flex-col gap-2">
        {LEVELS_FOR_LEGEND.map((level) => (
          <li key={level} className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="size-5 shrink-0 rounded-sm border-2"
              style={{
                backgroundColor: `${SEVERITY_STYLES[level].hex}40`, // 40 = 25% opacity, as on the map
                borderColor: SEVERITY_STYLES[level].stroke,
                borderStyle: level === 'UNKNOWN' ? 'dashed' : 'solid',
              }}
            />
            <SeverityBadge level={level} className="text-xs" />
          </li>
        ))}
        <li className="flex items-center gap-2">
          <span aria-hidden="true" className="grid size-7 place-items-center rounded-full border-2 border-white bg-brand shadow">
            <House className="size-4 text-white" />
          </span>
          <span className="text-sm font-semibold">{t('map.evacuationCentre')}</span>
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden="true" className="grid size-7 place-items-center rounded-md border-2 border-white bg-slate-800 shadow">
            <MessageSquareWarning className="size-4 text-white" />
          </span>
          <span className="text-sm font-semibold">{t('map.verifiedReport')}</span>
        </li>
      </ul>
      <p className="text-xs text-muted-foreground">{t('map.legendRule')}</p>
    </Card>
  )
}

/** Invisible anchor for ward labels. */
const LABEL_ANCHOR = L.divIcon({ className: '', html: '', iconSize: [0, 0] })

/** Used when there are no wards yet. */
const POKHARA: [[number, number], [number, number]] = [
  [28.19, 83.95],
  [28.24, 84.01],
]

/** Pixels kept free around the wards when zooming to them: more at the top for the labels. */
const FIT_PADDING: L.FitBoundsOptions = { paddingTopLeft: [56, 64], paddingBottomRight: [56, 32] }

/** A dark square with a white speech-bubble-with-warning icon: a verified community report.
 * Square, not round, so it differs from an evacuation centre by shape as well as colour. */
const REPORT_ICON = L.divIcon({
  className: 'report-marker',
  html:
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="#ffffff" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z"/><path d="M12 15h.01"/><path d="M12 7v4"/></svg>',
  iconSize: [32, 32],
  iconAnchor: [16, 16],
  popupAnchor: [0, -16],
})

/** A blue circle with a white house and white outline, drawn with HTML so no image files are needed. */
const CENTRE_ICON = L.divIcon({
  className: 'evac-marker',
  html:
    '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#ffffff" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  iconSize: [40, 40],
  iconAnchor: [20, 20],
  popupAnchor: [0, -20],
})
