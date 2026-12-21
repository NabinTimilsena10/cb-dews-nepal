/** Shapes of the staff API answers used by the dashboard (see the backend views named below). */
import type { Alert, DataSource, Level, ReportHazard, RiskHazard, Trigger } from '@/lib/types'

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
  /** Who a publish would reach by SMS (SIMULATED alerts: TEST recipients only). */
  target_sms: SmsTarget
  deliveries: Record<'PUSH' | 'SMS', DeliveryCounts>
  risk_assessments: WhyAssessment[]
  superseded_by: number[]
  /** The verified citizen report(s) this draft was made from. */
  source_reports: { id: number; hazard_type: ReportHazard; status: ReportStatus; is_simulated: boolean }[]
}

export interface SmsTarget {
  total: number
  /** SMS parts of all those messages together (what the provider charges for). */
  parts: number
  /** True for SIMULATED alerts: only recipients marked TEST get the SMS. */
  test_only: boolean
  by_ward: (WardName & { ward: number; recipients: number })[]
  /** The exact SMS text per language. */
  preview: { language: 'en' | 'ne'; text: string; parts: number; encoding: 'GSM-7' | 'UCS-2' }[]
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
  /** Set when an AUTHORITY or ADMIN marked this failed run as reviewed (never deleted). */
  acknowledged_at: string | null
  acknowledged_by: string | null
  acknowledgement_note: string
}

/** GET /api/dashboard/overview/ */
export interface Overview {
  generated_at: string
  alerts: { drafts_awaiting: number; drafts_expired: number; approved_awaiting_publish: number; active: number }
  reports: { submitted: number; under_review: number }
  ingestion: {
    last_run: IngestionRun | null
    last_success_at: string | null
    runs_24h: number
    by_status_24h: Record<IngestionStatus, number>
    /** Failed or partial in the last 24 h that nobody has reviewed yet (the red number). */
    open_failures_24h: number
    recent_failures: IngestionRun[]
    /** Acknowledged ones: kept, shown in the collapsed "Reviewed problems". */
    reviewed_failures_24h: number
    reviewed_failures: IngestionRun[]
    /** AUTHORITY or ADMIN (a COORDINATOR can read the card but not acknowledge). */
    can_acknowledge: boolean
  }
  push_24h: { sent: number; failed: number; queued: number; active_devices: number }
  sms_24h: {
    sent: number
    failed: number
    queued: number
    parts_sent: number
    active_recipients: number
    active_test_recipients: number
    /** "console" = nothing is really sent (logged only); "sparrow" = real SMS. */
    provider: string
  }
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

// --- Citizen hazard reports (backend apps/reports) ---

export type ReportStatus = 'SUBMITTED' | 'UNDER_REVIEW' | 'VERIFIED' | 'REJECTED' | 'DUPLICATE'
/** What the backend says the user may do now (services.allowed_actions). */
export type ReportAction = 'start_review' | 'verify' | 'reject' | 'duplicate' | 'withdraw' | 'create_alert'
/** The actions that change the report's status (create_alert makes an alert instead). */
export type ReportStatusAction = Exclude<ReportAction, 'create_alert'>

/** GET /api/reports/ (staff list) */
export interface StaffReport {
  id: number
  hazard_type: ReportHazard
  description: string
  latitude: number
  longitude: number
  location_accuracy_m: number | null
  /** True if the reporter moved the pin on the map away from the GPS point. */
  location_adjusted: boolean
  ward: number | null
  ward_name_en: string | null
  ward_name_ne: string | null
  in_pilot_area: boolean
  observed_at: string
  status: ReportStatus
  is_simulated: boolean
  is_test_run: boolean
  reporter_name: string
  photo_count: number
  reviewed_at: string | null
  review_note: string
  /** Optional reply staff wrote for the reporter; shown in their app. Not public. */
  reporter_message: string
  duplicate_of: number | null
  alert: number | null
  created_at: string
  updated_at: string
}

export interface ReportPhoto {
  id: number
  /** API paths; they need the login token (see usePhoto). */
  url: string
  thumbnail_url: string
  width: number
  height: number
}

export interface ReportSummary {
  id: number
  hazard_type: ReportHazard
  status: ReportStatus
  observed_at: string
  is_simulated: boolean
  ward_name_en: string | null
  ward_name_ne: string | null
}

/** GET /api/reports/<id>/ (backend apps/reports/detail.py) */
export interface ReportDetail {
  report: StaffReport
  photos: ReportPhoto[]
  reporter: Person & { phone: string }
  reviewed_by: Person | null
  duplicate_of: ReportSummary | null
  duplicates: ReportSummary[]
  duplicate_hints: (ReportSummary & { distance_m: number })[]
  alert: { id: number; status: AlertStatus; title_en: string; title_ne: string; source_type: string } | null
  allowed_actions: ReportAction[]
  duplicate_radius_m: number
  duplicate_window_hours: number
}

// --- SMS recipients (backend apps/notifications, AUTHORITY / ADMIN only) ---

/** GET /api/sms-recipients/ */
export interface SmsRecipient {
  id: number
  name: string
  phone: string
  language: 'ne' | 'en'
  wards: number[]
  role_note: string
  /** "2026-12-20" */
  consent_given_on: string
  /** A test phone: gets SIMULATED alerts. Only test recipients ever get SIMULATED alerts. */
  is_test: boolean
  is_active: boolean
  added_by: number | null
  added_by_name: string | null
  created_at: string
  updated_at: string
}

/** What the add / edit form sends (POST, PATCH /api/sms-recipients/). */
export interface SmsRecipientInput {
  name: string
  phone: string
  language: 'ne' | 'en'
  wards: number[]
  role_note: string
  consent_given_on: string
  is_test: boolean
}
