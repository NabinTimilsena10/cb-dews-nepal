/**
 * One hook per API address, using TanStack Query. It caches answers, shows the old data
 * while refreshing, refreshes when the tab gets focus again, and retries once on failure.
 */
import { useQuery } from '@tanstack/react-query'

import { ApiError, getJson } from './api'
import type {
  Alert,
  CentreCollection,
  CurrentRisk,
  EmergencyContact,
  SafetyGuideline,
  VerifiedReportCollection,
  WardCollection,
} from './types'

const ONE_MINUTE = 60_000

/**
 * includeTest: also the made-up TEST wards (Demo Ward A/B). Only the dashboard asks for them;
 * the public pages never do, so the public never sees test wards.
 */
export interface WardOptions {
  includeTest?: boolean
}

function withTest(path: string, { includeTest = false }: WardOptions): string {
  return includeTest ? `${path}?include_test=true` : path
}

/** Risk changes every 15 minutes at most (new weather data), so check every minute. */
export function useCurrentRisk(options: WardOptions = {}) {
  return useQuery({
    queryKey: ['risk', 'current', !!options.includeTest],
    queryFn: ({ signal }) => getJson<CurrentRisk>(withTest('/api/risk/current/', options), signal),
    refetchInterval: ONE_MINUTE,
  })
}

export function useActiveAlerts() {
  return useQuery({
    queryKey: ['alerts', 'active'],
    queryFn: ({ signal }) => getJson<Alert[]>('/api/alerts/active/', signal),
    refetchInterval: ONE_MINUTE,
  })
}

export function useAlert(id: number) {
  return useQuery({
    queryKey: ['alerts', id],
    queryFn: ({ signal }) => getJson<Alert>(`/api/alerts/${id}/`, signal),
    // 404 = not published or cancelled: asking again will not help.
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 1,
  })
}

/** Ward boundaries rarely change. */
export function useWards(options: WardOptions = {}) {
  return useQuery({
    queryKey: ['wards', !!options.includeTest],
    queryFn: ({ signal }) => getJson<WardCollection>(withTest('/api/wards/', options), signal),
    staleTime: 60 * ONE_MINUTE,
  })
}

export function useEvacuationCentres(options: WardOptions = {}) {
  return useQuery({
    queryKey: ['evacuation-centres', !!options.includeTest],
    queryFn: ({ signal }) => getJson<CentreCollection>(withTest('/api/evacuation-centres/', options), signal),
    staleTime: 10 * ONE_MINUTE,
  })
}

/** Citizen reports verified by an authority (last 48 hours), for the public map. */
export function useVerifiedReports() {
  return useQuery({
    queryKey: ['reports', 'verified'],
    queryFn: ({ signal }) => getJson<VerifiedReportCollection>('/api/reports/verified/', signal),
    refetchInterval: ONE_MINUTE,
  })
}

/** Emergency numbers change rarely (an admin edits them). */
export function useContacts() {
  return useQuery({
    queryKey: ['contacts'],
    queryFn: ({ signal }) => getJson<EmergencyContact[]>('/api/contacts/', signal),
    staleTime: 10 * ONE_MINUTE,
  })
}

export function useGuidelines() {
  return useQuery({
    queryKey: ['guidelines'],
    queryFn: ({ signal }) => getJson<SafetyGuideline[]>('/api/guidelines/', signal),
    staleTime: 10 * ONE_MINUTE,
  })
}
