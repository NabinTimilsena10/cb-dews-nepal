/** Shapes of the staff API answers used by the dashboard (see the backend views named below). */
import type { Alert, DataSource, Level, RiskHazard, Trigger } from '@/lib/types'

export type AlertStatus = 'DRAFT' | 'APPROVED' | 'PUBLISHED' | 'CANCELLED'
export type AlertAction = 'edit' | 'approve' | 'publish' | 'cancel'
/** The actions that change the status and need a confirmation dialog. */
export type StatusAction = Exclude<AlertAction, 'edit'>

/** GET /api/alerts/ (staff) */
export interface StaffAlert extends Alert {
  status: AlertStatus
  /** Made by an automated test account (e2e_check, Playwright). */
  is_test_run: boolean
  created_by: number | null
  approved_by: number | null
  approved_at: string | null
  cancelled_reason: string
  created_at: string
  updated_at: string
}

export interface WardName {
  id: number
  name_en: string
  name_ne: string
}

export interface Person {
  id: number
  full_name: string
  role: string
}

export interface Threshold {
  id: number
  hazard: RiskHazard
  metric: string
  ward: number | null
  moderate_mm: number
  high_mm: number
  critical_mm: number
  notes?: string
}

/** One risk assessment that led to an automatic draft (the "why"). */
export interface WhyAssessment {
  id: number
  ward: number
  ward_name_en: string
  ward_name_ne: string
  hazard: RiskHazard
  level: Level
  assessed_at: string
  data_source: DataSource
  data_until: string | null
  metrics: Record<string, Record<string, number | null>>
  triggered_by: (Trigger & { threshold_id?: number })[]
  thresholds: Threshold[]
}

export type DeliveryCounts = Record<'QUEUED' | 'SENT' | 'FAILED', number>

/** GET /api/alerts/<id>/review/ (backend apps/alerts/review.py) */
export interface AlertReview {
  alert: StaffAlert
  wards: WardName[]
  created_by: Person | null
  approved_by: Person | null
  allowed_actions: AlertAction[]
  target_devices: { total: number; by_ward: (WardName & { ward: number; devices: number })[] }
  deliveries: Record<'PUSH' | 'SMS', DeliveryCounts>
  risk_assessments: WhyAssessment[]
  superseded_by: number[]
}

export type IngestionStatus = 'RUNNING' | 'SUCCESS' | 'PARTIAL' | 'FAILED'

export interface IngestionRun {
  id: number
  source: DataSource
  status: IngestionStatus
  started_at: string
  finished_at: string | null
  records_saved: number
  error: string
}

/** GET /api/dashboard/overview/ */
export interface Overview {
  generated_at: string
  alerts: { drafts_awaiting: number; drafts_expired: number; approved_awaiting_publish: number; active: number }
  ingestion: {
    last_run: IngestionRun | null
    last_success_at: string | null
    runs_24h: number
    by_status_24h: Record<IngestionStatus, number>
    recent_failures: IngestionRun[]
  }
  push_24h: { sent: number; failed: number; queued: number; active_devices: number }
}

export interface RainfallPoint {
  observed_at: string
  source: 'MODELLED' | 'SIMULATED'
  is_forecast: boolean
  rainfall_mm: number
}

/** GET /api/dashboard/rainfall/?ward= */
export interface Rainfall {
  ward: WardName
  now: string
  past_hours: number
  forecast_hours: number
  last_updated: string | null
  series: RainfallPoint[]
  thresholds: Threshold[]
}

/** GET /api/audit/ */
export interface AuditEntry {
  id: number
  created_at: string
  action: string
  actor: number | null
  actor_name: string | null
  actor_role: string | null
  target_type: string
  target_id: string
  details: Record<string, unknown>
}

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

/** What the create / edit form sends (POST /api/alerts/, PATCH /api/alerts/<id>/). */
export interface AlertInput {
  title_en: string
  title_ne: string
  message_en: string
  message_ne: string
  instructions_en: string
  instructions_ne: string
  hazard: string
  severity: string
  source_type: string
  source_name: string
  source_url: string
  wards: number[]
  expires_at: string
}
