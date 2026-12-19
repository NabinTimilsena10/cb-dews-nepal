/**
 * Dashboard data, through apiRequest() (adds the login token). Every key starts with
 * "staff", so all of it is removed from memory at logout (see AuthProvider).
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError } from '@/lib/api'
import { apiRequest } from '@/lib/auth'

import type { AlertInput, AlertReview, AuditEntry, Overview, Page, Rainfall, StaffAlert, StatusAction } from './types'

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
