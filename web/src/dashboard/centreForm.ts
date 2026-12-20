/**
 * The add / edit evacuation centre form, without React: the values, the checks and what is
 * sent. Kept separate so the rules can be unit tested. The backend checks again
 * (EvacuationCentre.clean in apps/geo/models.py).
 *
 * Rule: we only list centres someone has checked. Every real centre needs who verified it
 * (source) and when. We never invent centres.
 */
import type { CentreFeature, DataSource } from '@/lib/types'

import { nepalToday } from './smsRecipientForm'

export type CentreSource = Extract<DataSource, 'OFFICIAL' | 'OPEN_DATA' | 'SIMULATED'>

export interface CentreFormValues {
  name_en: string
  name_ne: string
  /** Typed as text so a half-typed number can be shown and checked. */
  latitude: string
  longitude: string
  capacity: string
  facilities: string
  contact_phone: string
  data_source: CentreSource
  source_name: string
  source_url: string
  /** "2026-12-20" */
  verified_on: string
  is_active: boolean
}

export type CentreFormError =
  | 'required' | 'tooLong' | 'latitude' | 'longitude' | 'outsideNepal' | 'capacity' | 'url' | 'dateFuture' | 'phone'
export type CentreFormErrors = Partial<Record<keyof CentreFormValues, CentreFormError>>

/** The JSON sent to POST/PATCH /api/evacuation-centres/ (a GeoJSON Feature). */
export interface CentreInput {
  type: 'Feature'
  geometry: { type: 'Point'; coordinates: [number, number] }
  properties: {
    name_en: string
    name_ne: string
    capacity: number
    facilities: string
    contact_phone: string
    data_source: CentreSource
    source_name: string
    source_url: string
    verified_on: string | null
    is_active: boolean
  }
}

// Roughly Nepal: a typing mistake (e.g. latitude and longitude swapped) is caught at once.
const NEPAL = { south: 26.3, north: 30.5, west: 80.0, east: 88.3 }

export function emptyCentreForm(): CentreFormValues {
  return {
    name_en: '', name_ne: '', latitude: '', longitude: '', capacity: '', facilities: '', contact_phone: '',
    data_source: 'OFFICIAL', source_name: '', source_url: '', verified_on: '', is_active: true,
  }
}

export function formFromCentre(c: CentreFeature): CentreFormValues {
  const p = c.properties
  const [lng, lat] = c.geometry.coordinates
  return {
    name_en: p.name_en, name_ne: p.name_ne, latitude: String(lat), longitude: String(lng), capacity: String(p.capacity),
    facilities: p.facilities, contact_phone: p.contact_phone, data_source: p.data_source as CentreSource,
    source_name: p.source_name, source_url: p.source_url, verified_on: p.verified_on ?? '', is_active: p.is_active,
  }
}

/** 6 decimals (about 10 cm) is more than enough for a building. */
export function roundCoordinate(value: number): string {
  return String(Math.round(value * 1e6) / 1e6)
}

function toNumber(text: string): number | null {
  const value = Number(text.trim())
  return text.trim() !== '' && Number.isFinite(value) ? value : null
}

export function validateCentreForm(values: CentreFormValues, now: Date = new Date()): CentreFormErrors {
  const errors: CentreFormErrors = {}
  for (const field of ['name_en', 'name_ne'] as const) {
    if (!values[field].trim()) errors[field] = 'required'
    else if (values[field].trim().length > 150) errors[field] = 'tooLong'
  }
  const lat = toNumber(values.latitude)
  const lng = toNumber(values.longitude)
  if (values.latitude.trim() === '') errors.latitude = 'required'
  else if (lat === null || lat < -90 || lat > 90) errors.latitude = 'latitude'
  if (values.longitude.trim() === '') errors.longitude = 'required'
  else if (lng === null || lng < -180 || lng > 180) errors.longitude = 'longitude'
  if (!errors.latitude && !errors.longitude && lat !== null && lng !== null) {
    if (lat < NEPAL.south || lat > NEPAL.north || lng < NEPAL.west || lng > NEPAL.east) errors.latitude = 'outsideNepal'
  }
  const capacity = toNumber(values.capacity)
  if (values.capacity.trim() === '') errors.capacity = 'required'
  else if (capacity === null || capacity < 0 || !Number.isInteger(capacity)) errors.capacity = 'capacity'
  if (values.contact_phone.trim().length > 20) errors.contact_phone = 'phone'
  if (values.data_source !== 'SIMULATED') {
    if (!values.source_name.trim()) errors.source_name = 'required'
    if (!values.verified_on) errors.verified_on = 'required'
  }
  if (values.source_name.trim().length > 150) errors.source_name = 'tooLong'
  if (values.verified_on && values.verified_on > nepalToday(now)) errors.verified_on = 'dateFuture'
  if (values.source_url.trim() && !/^https?:\/\/\S+$/.test(values.source_url.trim())) errors.source_url = 'url'
  return errors
}

export function toCentreInput(values: CentreFormValues): CentreInput {
  return {
    type: 'Feature',
    geometry: { type: 'Point', coordinates: [Number(values.longitude), Number(values.latitude)] },
    properties: {
      name_en: values.name_en.trim(),
      name_ne: values.name_ne.trim(),
      capacity: Number(values.capacity),
      facilities: values.facilities.trim(),
      contact_phone: values.contact_phone.trim(),
      data_source: values.data_source,
      source_name: values.source_name.trim(),
      source_url: values.source_url.trim(),
      verified_on: values.verified_on || null,
      is_active: values.is_active,
    },
  }
}

/** A server error's field name -> the form field it belongs to (null = show it above the form). */
export function centreServerField(field: string): keyof CentreFormValues | null {
  if (field === 'location') return 'latitude'
  const known: string[] = Object.keys(emptyCentreForm())
  return known.includes(field) ? (field as keyof CentreFormValues) : null
}

