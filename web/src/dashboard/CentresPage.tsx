import 'leaflet/dist/leaflet.css'

import L from 'leaflet'
import { House, MapPin, Pencil, Plus, Save, X } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleMarker, MapContainer, Marker, Polygon, TileLayer, Tooltip, useMapEvents } from 'react-leaflet'

import { useAuth } from '@/auth/context'
import { DemoBadge } from '@/components/DemoBadge'
import { EmptyState, LoadingRegion } from '@/components/States'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { describedBy, Field, Input, Select, Textarea } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { ApiError } from '@/lib/api'
import { canChangeAlerts } from '@/lib/auth'
import { formatDate, formatNumber } from '@/lib/format'
import { pilotWardBounds, wardsWithoutCentres } from '@/lib/geo'
import type { CentreFeature, WardFeature } from '@/lib/types'
import { cn } from '@/lib/utils'

import { ApiErrorState, useErrorText } from './ApiErrorState'
import {
  centreServerField,
  emptyCentreForm,
  formFromCentre,
  roundCoordinate,
  toCentreInput,
  validateCentreForm,
  type CentreFormErrors,
  type CentreFormValues,
} from './centreForm'
import { useSaveCentre, useStaffCentres } from './queries'
import { useStaffWards, useWardLabel } from './wards'

/**
 * /dashboard/centres: the evacuation centres. Every staff member can see them; AUTHORITY and
 * ADMIN can add and change them. Only centres someone has verified may be added: each needs who
 * verified it and when. Centres are switched off rather than deleted, so the record stays.
 * (Default export: loaded lazily, with the map library.)
 */
export default function CentresPage() {
  const { t } = useTranslation()
  const { state } = useAuth()
  const canChange = state.status === 'signedIn' && canChangeAlerts(state.user.role)
  const centres = useStaffCentres()
  const wards = useStaffWards()
  const [editing, setEditing] = useState<null | 'new' | CentreFeature>(null)
  const [notice, setNotice] = useState<string | null>(null)

  function open(target: null | 'new' | CentreFeature) {
    setNotice(null)
    setEditing(target)
  }

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.centres.title')} · ${t('dashboard.title')}`}</title>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex max-w-3xl flex-col gap-1">
          <h1>{t('dashboard.centres.title')}</h1>
          <p className="text-muted-foreground">{t('dashboard.centres.intro')}</p>
        </div>
        {canChange && editing === null && (
          <Button onClick={() => open('new')}>
            <Plus aria-hidden="true" />
            {t('dashboard.centres.add')}
          </Button>
        )}
      </div>
      {wards.data && centres.data && <Coverage wards={wards.data.features} centres={centres.data.features} />}
      <p role="status" className={cn(notice ? 'rounded-md border border-sev-low/40 bg-sev-low/10 px-4 py-3 font-semibold' : 'sr-only')}>
        {notice}
      </p>
      {editing !== null && (
        <CentreForm
          key={editing === 'new' ? 'new' : editing.id}
          centre={editing === 'new' ? undefined : editing}
          wards={wards.data?.features ?? []}
          onDone={(message) => {
            setEditing(null)
            setNotice(message)
          }}
        />
      )}
      {centres.isPending ? (
        <LoadingRegion>
          <Skeleton className="h-48" />
        </LoadingRegion>
      ) : centres.isError ? (
        <ApiErrorState error={centres.error} onRetry={() => void centres.refetch()} />
      ) : centres.data.features.length === 0 ? (
        <EmptyState>{t('dashboard.centres.none')}</EmptyState>
      ) : (
        <CentreList centres={centres.data.features} wards={wards.data?.features ?? []} canChange={canChange} onEdit={open} />
      )}
    </div>
  )
}

/** Which real wards have a verified centre, and which do not yet. */
function Coverage({ wards, centres }: { wards: WardFeature[]; centres: CentreFeature[] }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const missing = wardsWithoutCentres(wards.filter((w) => w.properties.is_pilot), centres)
  if (missing.length === 0) return null
  return (
    <Card className="gap-2 border-amber-300 bg-amber-50 text-amber-950" data-testid="centre-coverage">
      <p className="font-semibold">{t('dashboard.centres.missingTitle')}</p>
      <ul className="list-disc ps-5">
        {missing.map((w) => (
          <li key={w.id}>
            {t('dashboard.centres.missingWard', { ward: localized(w.properties, 'name', language) })}
          </li>
        ))}
      </ul>
      <p className="text-sm">{t('dashboard.centres.missingHint')}</p>
    </Card>
  )
}

function CentreList({
  centres,
  wards,
  canChange,
  onEdit,
}: {
  centres: CentreFeature[]
  wards: WardFeature[]
  canChange: boolean
  onEdit: (c: CentreFeature) => void
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const wardLabel = useWardLabel()
  const wardName = (id: number | null) => {
    const ward = wards.find((w) => Number(w.id) === id)
    return ward ? wardLabel(ward) : t('dashboard.centres.noWard')
  }
  return (
    <Card className="gap-3" data-testid="centre-list">
      <CardHeader>
        <h2>{t('dashboard.centres.count', { count: centres.length, n: formatNumber(centres.length, language) })}</h2>
      </CardHeader>
      <ul className="flex flex-col gap-3">
        {centres.map((c) => {
          const p = c.properties
          return (
            <li key={c.id} className={cn('flex flex-col gap-1.5 rounded-md border border-border p-3', !p.is_active && 'bg-muted text-muted-foreground')}>
              <span className="flex flex-wrap items-center gap-2 font-semibold">
                <House aria-hidden="true" className="size-4 text-brand" />
                {localized(p, 'name', language)}
                {p.data_source === 'SIMULATED' && <DemoBadge className="text-xs" />}
                {!p.is_active && <Badge className="border-border bg-muted text-muted-foreground">{t('dashboard.centres.closed')}</Badge>}
              </span>
              <span className="text-sm">
                {wardName(p.ward)} · {t('map.capacity', { people: formatNumber(p.capacity, language) })}
              </span>
              <span className="text-sm text-muted-foreground">
                {p.data_source === 'SIMULATED'
                  ? t('dashboard.centres.simulated')
                  : t('dashboard.centres.verifiedBy', {
                      source: p.source_name,
                      date: p.verified_on ? formatDate(p.verified_on, language) : '–',
                      kind: t(`dataSource.${p.data_source}`),
                    })}
                {p.source_url && (
                  <>
                    {' · '}
                    <a href={p.source_url} target="_blank" rel="noreferrer">{t('dashboard.centres.sourceLink')}</a>
                  </>
                )}
              </span>
              {canChange && (
                <span>
                  <Button variant="outline" size="sm" onClick={() => onEdit(c)} aria-label={t('dashboard.centres.editNamed', { name: p.name_en })}>
                    <Pencil aria-hidden="true" />
                    {t('dashboard.centres.edit')}
                  </Button>
                </span>
              )}
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

function CentreForm({ centre, wards, onDone }: { centre?: CentreFeature; wards: WardFeature[]; onDone: (message: string) => void }) {
  const { t } = useTranslation()
  const save = useSaveCentre()
  const errorText = useErrorText()
  const [values, setValues] = useState<CentreFormValues>(centre ? formFromCentre(centre) : emptyCentreForm())
  const [errors, setErrors] = useState<CentreFormErrors>({})
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({})
  const [general, setGeneral] = useState<string | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)

  function set<K extends keyof CentreFormValues>(key: K, value: CentreFormValues[K]) {
    setValues((v) => ({ ...v, [key]: value }))
    setErrors((current) => without(current, key))
    setServerErrors((current) => without(current, key))
  }

  function place(lat: number, lng: number) {
    set('latitude', roundCoordinate(lat))
    set('longitude', roundCoordinate(lng))
  }

  function message(key: keyof CentreFormValues): string | undefined {
    const code = errors[key]
    return code ? t(`dashboard.centres.errors.${code}`) : serverErrors[key]
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setGeneral(null)
    const found = validateCentreForm(values)
    setErrors(found)
    setServerErrors({})
    if (Object.keys(found).length > 0) {
      heading.current?.focus()
      return
    }
    try {
      const saved = await save.mutateAsync({ id: centre?.id, input: toCentreInput(values) })
      onDone(t(centre ? 'dashboard.centres.saved' : 'dashboard.centres.added', { name: saved.properties.name_en }))
    } catch (error) {
      const fields: Record<string, string> = {}
      const other: string[] = []
      if (error instanceof ApiError) {
        for (const [field, text] of Object.entries(error.fieldErrors())) {
          const key = centreServerField(field)
          if (key) fields[key] = text
          else other.push(text)
        }
      }
      setServerErrors(fields)
      setGeneral(other.join(' ') || (Object.keys(fields).length ? null : errorText(error, t('dashboard.centres.failed'))))
      heading.current?.focus()
    }
  }

  const hasErrors = Object.keys(errors).length > 0 || Object.keys(serverErrors).length > 0 || general
  const title = centre ? t('dashboard.centres.editTitle', { name: centre.properties.name_en }) : t('dashboard.centres.addTitle')
  const lat = Number(values.latitude)
  const lng = Number(values.longitude)
  const hasPoint = values.latitude.trim() !== '' && values.longitude.trim() !== '' && Number.isFinite(lat) && Number.isFinite(lng)

  return (
    <Card className="gap-4" data-testid="centre-form">
      <form onSubmit={submit} noValidate className="flex flex-col gap-4">
        <h2 ref={heading} tabIndex={-1} className="text-lg outline-none">{title}</h2>
        {hasErrors && (
          <p className="rounded-md border border-destructive/50 bg-destructive/5 px-3 py-2 text-sm font-semibold text-destructive">
            {general ?? t('dashboard.centres.fixErrors')}
          </p>
        )}
        <div className="grid gap-4 md:grid-cols-2">
          <Field id="c-name-en" label={t('dashboard.centres.nameEn')} error={message('name_en')}>
            <Input id="c-name-en" value={values.name_en} onChange={(e) => set('name_en', e.target.value)} {...describedBy('c-name-en', false, message('name_en'))} />
          </Field>
          <Field id="c-name-ne" label={t('dashboard.centres.nameNe')} error={message('name_ne')}>
            <Input id="c-name-ne" lang="ne" value={values.name_ne} onChange={(e) => set('name_ne', e.target.value)} {...describedBy('c-name-ne', false, message('name_ne'))} />
          </Field>
        </div>

        <fieldset className="flex flex-col gap-2">
          <legend className="flex items-center gap-2 font-semibold">
            <MapPin aria-hidden="true" className="size-4" />
            {t('dashboard.centres.location')}
          </legend>
          <p className="text-sm text-muted-foreground">{t('dashboard.centres.locationHint')}</p>
          <div className="h-72 overflow-hidden rounded-md border border-border">
            <PickerMap wards={wards} point={hasPoint ? [lat, lng] : null} onPick={place} />
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <Field id="c-lat" label={t('dashboard.centres.latitude')} error={message('latitude')}>
              <Input id="c-lat" inputMode="decimal" placeholder="28.2132" value={values.latitude} onChange={(e) => set('latitude', e.target.value)} {...describedBy('c-lat', false, message('latitude'))} />
            </Field>
            <Field id="c-lng" label={t('dashboard.centres.longitude')} error={message('longitude')}>
              <Input id="c-lng" inputMode="decimal" placeholder="83.9933" value={values.longitude} onChange={(e) => set('longitude', e.target.value)} {...describedBy('c-lng', false, message('longitude'))} />
            </Field>
          </div>
        </fieldset>

        <div className="grid gap-4 md:grid-cols-2">
          <Field id="c-capacity" label={t('dashboard.centres.capacity')} error={message('capacity')}>
            <Input id="c-capacity" inputMode="numeric" value={values.capacity} onChange={(e) => set('capacity', e.target.value)} {...describedBy('c-capacity', false, message('capacity'))} />
          </Field>
          <Field id="c-phone" label={t('dashboard.centres.phone')} error={message('contact_phone')}>
            <Input id="c-phone" type="tel" value={values.contact_phone} onChange={(e) => set('contact_phone', e.target.value)} {...describedBy('c-phone', false, message('contact_phone'))} />
          </Field>
          <Field id="c-facilities" label={t('dashboard.centres.facilities')} hint={t('dashboard.centres.facilitiesHint')} error={message('facilities')} className="md:col-span-2">
            <Textarea id="c-facilities" value={values.facilities} onChange={(e) => set('facilities', e.target.value)} {...describedBy('c-facilities', true, message('facilities'))} />
          </Field>
        </div>

        <fieldset className="flex flex-col gap-3 rounded-md border border-border p-3">
          <legend className="px-1 font-semibold">{t('dashboard.centres.verification')}</legend>
          <p className="text-sm text-muted-foreground">{t('dashboard.centres.verificationHint')}</p>
          <div className="grid gap-4 md:grid-cols-2">
            <Field id="c-source" label={t('dashboard.centres.sourceName')} hint={t('dashboard.centres.sourceNameHint')} error={message('source_name')}>
              <Input id="c-source" value={values.source_name} onChange={(e) => set('source_name', e.target.value)} {...describedBy('c-source', true, message('source_name'))} />
            </Field>
            <Field id="c-verified" label={t('dashboard.centres.verifiedOn')} error={message('verified_on')}>
              <Input id="c-verified" type="date" value={values.verified_on} onChange={(e) => set('verified_on', e.target.value)} {...describedBy('c-verified', false, message('verified_on'))} />
            </Field>
            <Field id="c-kind" label={t('dashboard.centres.kind')} error={message('data_source')}>
              <Select id="c-kind" value={values.data_source} onChange={(e) => set('data_source', e.target.value as CentreFormValues['data_source'])} {...describedBy('c-kind', false, message('data_source'))}>
                <option value="OFFICIAL">{t('dataSource.OFFICIAL')}</option>
                <option value="OPEN_DATA">{t('dataSource.OPEN_DATA')}</option>
                {/* Demo centres stay demo: SIMULATED is only offered for a centre that already is one. */}
                {centre?.properties.data_source === 'SIMULATED' && <option value="SIMULATED">{t('dataSource.SIMULATED')}</option>}
              </Select>
            </Field>
            <Field id="c-url" label={t('dashboard.centres.sourceUrl')} error={message('source_url')}>
              <Input id="c-url" type="url" placeholder="https://" value={values.source_url} onChange={(e) => set('source_url', e.target.value)} {...describedBy('c-url', false, message('source_url'))} />
            </Field>
          </div>
        </fieldset>

        <label className="flex min-h-11 cursor-pointer items-start gap-2 rounded-md border border-border bg-card px-3 py-2.5">
          <input type="checkbox" checked={values.is_active} className="mt-0.5 size-5 accent-brand" onChange={(e) => set('is_active', e.target.checked)} aria-describedby="c-active-hint" />
          <span className="flex flex-col gap-0.5">
            <span className="font-semibold">{t('dashboard.centres.active')}</span>
            <span id="c-active-hint" className="text-sm text-muted-foreground">{t('dashboard.centres.activeHint')}</span>
          </span>
        </label>

        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={save.isPending}>
            <Save aria-hidden="true" />
            {save.isPending ? t('dashboard.form.saving') : centre ? t('dashboard.centres.save') : t('dashboard.centres.addSubmit')}
          </Button>
          <Button type="button" variant="outline" onClick={() => onDone('')}>
            <X aria-hidden="true" />
            {t('dashboard.centres.close')}
          </Button>
        </div>
      </form>
    </Card>
  )
}

/** A map to click on: the ward outlines, and a marker where the centre is. */
function PickerMap({ wards, point, onPick }: { wards: WardFeature[]; point: [number, number] | null; onPick: (lat: number, lng: number) => void }) {
  const { t } = useTranslation()
  const wardLabel = useWardLabel()
  const bounds = pilotWardBounds(wards) ?? POKHARA
  return (
    <MapContainer bounds={bounds} boundsOptions={{ padding: [16, 16] }} zoomSnap={0.25} className="size-full cursor-crosshair" aria-label={t('dashboard.centres.mapLabel')}>
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        maxZoom={19}
      />
      {wards.map((ward) => (
        <Polygon
          key={ward.id}
          positions={ward.geometry.coordinates.map((polygon) => polygon.map((ring) => ring.map(([lng, lat]): L.LatLngTuple => [lat, lng])))}
          pathOptions={{ color: ward.properties.is_test ? '#7c3aed' : '#0d47a1', weight: 2, fillOpacity: 0.04, dashArray: '6 4' }}
          interactive={false}
        >
          <Tooltip sticky>{wardLabel(ward)}</Tooltip>
        </Polygon>
      ))}
      {point && (
        <>
          <CircleMarker center={point} radius={14} pathOptions={{ color: '#0d47a1', weight: 2, fillOpacity: 0.1 }} interactive={false} />
          <Marker position={point} icon={PIN} interactive={false} />
        </>
      )}
      <ClickToPick onPick={onPick} />
    </MapContainer>
  )
}

function ClickToPick({ onPick }: { onPick: (lat: number, lng: number) => void }) {
  useMapEvents({ click: (event) => onPick(event.latlng.lat, event.latlng.lng) })
  return null
}

const POKHARA: [[number, number], [number, number]] = [
  [28.19, 83.95],
  [28.24, 84.01],
]

/** Same look as an evacuation centre on the public map. */
const PIN = L.divIcon({
  className: 'evac-marker',
  html:
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="#ffffff" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  iconSize: [32, 32],
  iconAnchor: [16, 16],
})

/** A copy of the object without one key. */
function without<T extends object>(object: T, key: string): T {
  const copy = { ...object }
  delete (copy as Record<string, unknown>)[key]
  return copy
}
