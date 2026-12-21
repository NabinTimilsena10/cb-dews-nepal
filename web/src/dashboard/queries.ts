/**
 * Dashboard data, through apiRequest() (adds the login token). Every key starts with
 * "staff", so all of it is removed from memory at logout (see AuthProvider).
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError } from '@/lib/api'
import { apiRequest } from '@/lib/auth'
import type { CentreCollection, CentreFeature } from '@/lib/types'

import type { CentreInput } from './centreForm'

import type {
  AlertInput, AlertReview, AuditEntry, IngestionRun, Overview, Page, Rainfall, ReportDetail, ReportStatusAction, SmsRecipient, SmsRecipientInput,
  StaffAlert, StaffReport, StatusAction,
} from './types'

const ONE_MINUTE = 60_000

/** Do not retry what cannot succeed by retrying (not allowed, not found, bad input, rate limit). */
function retry(count: number, error: unknown) {
  return !(error instanceof ApiError && [400, 401, 403, 404, 429].includes(error.status)) && count < 1
}

/** ?a=1&b=2 from an object, leaving out empty values. */
export function queryString(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export function useOverview() {
  return useQuery({
    queryKey: ['staff', 'overview'],
    queryFn: ({ signal }) => apiRequest<Overview>('/api/dashboard/overview/', { signal }),
    refetchInterval: ONE_MINUTE,
    retry,
  })
}

export interface AlertFilters {
  /** "open" (drafts, approved, active) or "history" (cancelled, expired). */
  view?: AlertView
  status?: string
  source_type?: string
  hazard?: string
  wards?: string
}

export type AlertView = 'open' | 'history'

export function useStaffAlerts(filters: AlertFilters) {
  return useQuery({
    queryKey: ['staff', 'alerts', filters],
    queryFn: ({ signal }) => apiRequest<StaffAlert[]>(`/api/alerts/${queryString({ ...filters })}`, { signal }),
    placeholderData: keepPreviousData, // keep the old rows visible while a new filter loads
    refetchInterval: ONE_MINUTE,
    retry,
  })
}

export function useAlertReview(id: number) {
  return useQuery({
    queryKey: ['staff', 'alerts', id, 'review'],
    queryFn: ({ signal }) => apiRequest<AlertReview>(`/api/alerts/${id}/review/`, { signal }),
    retry,
  })
}

export function useRainfall(ward: number | undefined) {
  return useQuery({
    queryKey: ['staff', 'rainfall', ward],
    queryFn: ({ signal }) => apiRequest<Rainfall>(`/api/dashboard/rainfall/?ward=${ward}`, { signal }),
    enabled: ward !== undefined,
    refetchInterval: 5 * ONE_MINUTE,
    retry,
  })
}

export interface AuditFilters {
  action?: string
  system?: string
  since?: string
  until?: string
  target_id?: string
}

export const AUDIT_PAGE_SIZE = 50

export function useAuditLog(filters: AuditFilters, offset: number) {
  return useQuery({
    queryKey: ['staff', 'audit', filters, offset],
    queryFn: ({ signal }) =>
      apiRequest<Page<AuditEntry>>(`/api/audit/${queryString({ ...filters, limit: AUDIT_PAGE_SIZE, offset })}`, { signal }),
    placeholderData: keepPreviousData,
    retry,
  })
}

export function useAuditActions() {
  return useQuery({
    queryKey: ['staff', 'audit-actions'],
    queryFn: ({ signal }) => apiRequest<string[]>('/api/audit/actions/', { signal }),
    staleTime: 5 * ONE_MINUTE,
    retry,
  })
}

/** After any change: refresh the dashboard AND the public alert lists. */
function useRefreshAll() {
  const client = useQueryClient()
  return () => Promise.all([client.invalidateQueries({ queryKey: ['staff'] }), client.invalidateQueries({ queryKey: ['alerts'] })])
}

export function useSaveAlert(id?: number) {
  const refreshAll = useRefreshAll()
  return useMutation({
    mutationFn: (input: AlertInput) =>
      id === undefined
        ? apiRequest<StaffAlert>('/api/alerts/', { method: 'POST', body: input })
        : apiRequest<StaffAlert>(`/api/alerts/${id}/`, { method: 'PATCH', body: input }),
    onSuccess: refreshAll,
  })
}

export function useAlertAction(id: number) {
  const refreshAll = useRefreshAll()
  return useMutation({
    mutationFn: ({ action, reason }: { action: StatusAction; reason?: string }) =>
      apiRequest<StaffAlert>(`/api/alerts/${id}/${action}/`, {
        method: 'POST',
        body: action === 'cancel' ? { reason } : undefined,
      }),
    onSettled: refreshAll, // also after an error: someone else may have changed the alert
  })
}

/** Mark a failed download as reviewed (AUTHORITY or ADMIN), with an optional note. */
export function useAcknowledgeRun() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, note }: { id: number; note: string }) =>
      apiRequest<IngestionRun>(`/api/monitoring/ingestion-runs/${id}/acknowledge/`, { method: 'POST', body: { note } }),
    onSettled: () => client.invalidateQueries({ queryKey: ['staff', 'overview'] }),
  })
}

// --- Citizen hazard reports ---

export interface ReportFilters {
  status?: string
  hazard_type?: string
  ward?: string
  /** "true" = only reports outside the pilot wards */
  outside?: string
  /** Nepal dates, YYYY-MM-DD */
  since?: string
  until?: string
}

export function useStaffReports(filters: ReportFilters) {
  return useQuery({
    queryKey: ['staff', 'reports', filters],
    queryFn: ({ signal }) => apiRequest<StaffReport[]>(`/api/reports/${queryString({ ...filters })}`, { signal }),
    placeholderData: keepPreviousData,
    refetchInterval: ONE_MINUTE,
    retry,
  })
}

export function useReportDetail(id: number) {
  return useQuery({
    queryKey: ['staff', 'reports', id, 'detail'],
    queryFn: ({ signal }) => apiRequest<ReportDetail>(`/api/reports/${id}/`, { signal }),
    retry,
  })
}

/**
 * A private photo as a data: URL. A normal <img src> cannot send the login token, so the photo
 * is downloaded with it and handed to the <img> as data. Cached, so it is downloaded once.
 */
export function usePhoto(path: string) {
  return useQuery({
    queryKey: ['staff', 'photo', path],
    queryFn: async ({ signal }) => {
      const blob = await apiRequest<Blob>(path, { signal, responseType: 'blob' })
      return new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(reader.result as string)
        reader.onerror = () => reject(reader.error)
        reader.readAsDataURL(blob)
      })
    },
    staleTime: Infinity, // a stored photo never changes
    retry,
  })
}

const REPORT_PATHS: Record<ReportStatusAction, string> = {
  start_review: 'start-review',
  verify: 'verify',
  reject: 'reject',
  duplicate: 'mark-duplicate',
  withdraw: 'withdraw',
}

export function useReportAction(id: number) {
  const refreshAll = useRefreshAll()
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({
      action,
      note,
      reporterMessage,
      duplicateOf,
    }: {
      action: ReportStatusAction
      note?: string
      /** Optional reply the reporter sees in the app (not the staff note). */
      reporterMessage?: string
      duplicateOf?: number
    }) =>
      apiRequest<ReportDetail>(`/api/reports/${id}/${REPORT_PATHS[action]}/`, {
        method: 'POST',
        body:
          action === 'start_review'
            ? undefined
            : {
                note: note ?? '',
                reporter_message: reporterMessage?.trim() ?? '',
                ...(action === 'duplicate' ? { duplicate_of: duplicateOf } : {}),
              },
      }),
    onSettled: () => Promise.all([refreshAll(), client.invalidateQueries({ queryKey: ['reports'] })]),
  })
}

/** "Create draft alert" from a VERIFIED report. Returns the new DRAFT alert. */
export function useCreateAlertFromReport(id: number) {
  const refreshAll = useRefreshAll()
  return useMutation({
    mutationFn: () => apiRequest<StaffAlert>(`/api/reports/${id}/create-alert/`, { method: 'POST' }),
    onSettled: refreshAll,
  })
}

// --- SMS recipients (AUTHORITY / ADMIN) ---

export function useSmsRecipients() {
  return useQuery({
    queryKey: ['staff', 'sms-recipients'],
    queryFn: ({ signal }) => apiRequest<SmsRecipient[]>('/api/sms-recipients/', { signal }),
    retry,
  })
}

/** Add (no id) or change a recipient. Also used to switch one off: { is_active: false }. */
export function useSaveSmsRecipient() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: Partial<SmsRecipientInput> & { is_active?: boolean } }) =>
      id === undefined
        ? apiRequest<SmsRecipient>('/api/sms-recipients/', { method: 'POST', body: input })
        : apiRequest<SmsRecipient>(`/api/sms-recipients/${id}/`, { method: 'PATCH', body: input }),
    // The overview and alert pages count recipients too.
    onSettled: () => client.invalidateQueries({ queryKey: ['staff'] }),
  })
}

// --- Evacuation centres ---

/** Every centre, closed ones and those in TEST wards included (staff only see closed ones). */
export function useStaffCentres() {
  return useQuery({
    queryKey: ['staff', 'centres'],
    queryFn: ({ signal }) => apiRequest<CentreCollection>('/api/evacuation-centres/?include_test=true', { signal }),
    retry,
  })
}

/** Add (no id) or change a centre. Afterwards the public map and lists are refreshed too. */
export function useSaveCentre() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: CentreInput | { properties: Partial<CentreInput['properties']> } }) =>
      id === undefined
        ? apiRequest<CentreFeature>('/api/evacuation-centres/', { method: 'POST', body: input })
        : apiRequest<CentreFeature>(`/api/evacuation-centres/${id}/`, { method: 'PATCH', body: { type: 'Feature', ...input } }),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ['staff', 'centres'] }),
        client.invalidateQueries({ queryKey: ['evacuation-centres'] }),
      ]),
  })
}
