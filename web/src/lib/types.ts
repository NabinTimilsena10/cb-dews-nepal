/**
 * The shapes of the public API's JSON answers (see the backend serializers).
 * Only what the public pages use is listed.
 */
import type { Feature, FeatureCollection, MultiPolygon, Point } from 'geojson'

/** Risk levels from the risk engine. UNKNOWN = no recent data: never treat it as safe. */
export type Level = 'UNKNOWN' | 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL'
/** Alert severities (an alert is never UNKNOWN). */
export type Severity = Exclude<Level, 'UNKNOWN'>
export type RiskHazard = 'FLOOD' | 'LANDSLIDE'
export type AlertHazard = RiskHazard | 'HEAVY_RAIN' | 'OTHER'
/** What a citizen can report. ROAD_BLOCKED exists only for reports. */
export type ReportHazard = AlertHazard | 'ROAD_BLOCKED'
/** Where an alert came from (decision D4). Always shown. */
export type SourceType = 'OFFICIAL' | 'ADMIN' | 'AUTO_THRESHOLD' | 'COMMUNITY' | 'SIMULATED'
/** Where data came from. SIMULATED = demo data, never real. OPEN_DATA = published openly by
 * others (e.g. OpenStreetMap ward boundaries), not by an authority. */
export type DataSource = 'OFFICIAL' | 'OPEN_DATA' | 'MODELLED' | 'COMMUNITY' | 'SIMULATED'

export interface Trigger {
  rule: string
  metric: string
  value: number
  threshold: number
  level: Level
  data_source: DataSource
}

/** GET /api/risk/current/ -> results[] */
export interface RiskAssessment {
  ward: number
  ward_name_en: string
  ward_name_ne: string
  hazard: RiskHazard
  level: Level
  assessed_at: string | null
  data_source: DataSource | null
  data_until: string | null
  /** e.g. { MODELLED: { RAIN_1H: 0, RAIN_24H: 3.2 } } */
  metrics: Record<string, Record<string, number | null>>
  triggered_by: Trigger[]
}

export interface CurrentRisk {
  /** The last successful weather download, or null if there has never been one. */
  last_updated: string | null
  note: string
  results: RiskAssessment[]
}

/** GET /api/alerts/active/ and /api/alerts/<id>/ */
export interface Alert {
  id: number
  title_en: string
  title_ne: string
  message_en: string
  message_ne: string
  instructions_en: string
  instructions_ne: string
  hazard: AlertHazard
  severity: Severity
  source_type: SourceType
  source_name: string
  source_url: string
  wards: number[]
  published_at: string | null
  expires_at: string
  supersedes: number | null
  is_active: boolean
}

export interface WardProperties {
  name_en: string
  name_ne: string
  ward_number: number
  municipality: string
  is_pilot: boolean
  /** A made-up TEST ward: only sent with ?include_test=true (dashboard). Never shown publicly. */
  is_test: boolean
  data_source: DataSource
  /** Where the boundary comes from, and the attribution its licence asks for. */
  source_name: string
  source_url: string
  licence: string
}
export type WardFeature = Feature<MultiPolygon, WardProperties> & { id: number }
export type WardCollection = FeatureCollection<MultiPolygon, WardProperties> & { features: WardFeature[] }

export interface CentreProperties {
  name_en: string
  name_ne: string
  ward: number | null
  capacity: number
  facilities: string
  contact_phone: string
  is_active: boolean
  data_source: DataSource
  /** Who verified the centre and when (required unless SIMULATED). */
  source_name: string
  source_url: string
  verified_on: string | null
}
export type CentreFeature = Feature<Point, CentreProperties> & { id: number }
export type CentreCollection = FeatureCollection<Point, CentreProperties> & { features: CentreFeature[] }

/** GET /api/reports/verified/: citizen reports VERIFIED by an authority, last 48 hours.
 * Deliberately no reporter, description or photos. */
export interface VerifiedReportProperties {
  hazard_type: ReportHazard
  observed_at: string
  verified_at: string | null
  ward: number | null
  is_simulated: boolean
}
export type VerifiedReportFeature = Feature<Point, VerifiedReportProperties> & { id: number }
export type VerifiedReportCollection = FeatureCollection<Point, VerifiedReportProperties> & {
  hours: number
  features: VerifiedReportFeature[]
}

export type ContactCategory = 'POLICE' | 'FIRE' | 'AMBULANCE' | 'DISASTER' | 'TRAFFIC' | 'OTHER'

/** GET /api/contacts/: an emergency number with its source and the day it was checked. */
export interface EmergencyContact {
  id: number
  name_en: string
  name_ne: string
  category: ContactCategory
  phone: string
  /** null = a national number that works everywhere */
  ward: number | null
  source_name: string
  source_url: string
  /** "YYYY-MM-DD" */
  verified_on: string
  display_order: number
}

export type GuidelineHazard = 'FLOOD' | 'LANDSLIDE' | 'HEAVY_RAIN' | 'GENERAL'
export type GuidelinePhase = 'BEFORE' | 'DURING' | 'AFTER'

/** GET /api/guidelines/ */
export interface SafetyGuideline {
  id: number
  hazard: GuidelineHazard
  phase: GuidelinePhase
  title_en: string
  title_ne: string
  body_en: string
  body_ne: string
  source_name: string
  source_url: string
  /** true = prototype text, not yet reviewed against official material */
  is_prototype: boolean
  order: number
  version: number
  updated_at: string
}
