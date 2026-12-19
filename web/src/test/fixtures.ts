/** Example API answers for tests. All SIMULATED or clearly fake. */
import type { Alert, RiskAssessment } from '@/lib/types'

export function makeAssessment(overrides: Partial<RiskAssessment> = {}): RiskAssessment {
  return {
    ward: 1,
    ward_name_en: 'Demo Ward A',
    ward_name_ne: 'डेमो वडा A',
    hazard: 'FLOOD',
    level: 'LOW',
    assessed_at: '2026-12-19T08:00:00Z',
    data_source: 'MODELLED',
    data_until: '2026-12-19T08:00:00Z',
    metrics: { MODELLED: { RAIN_1H: 0, RAIN_24H: 1.5 } },
    triggered_by: [],
    ...overrides,
  }
}

export function makeAlert(overrides: Partial<Alert> = {}): Alert {
  return {
    id: 7,
    title_en: '[TEST] Flood alert',
    title_ne: '[परीक्षण] बाढी चेतावनी',
    message_en: 'Test message.',
    message_ne: 'परीक्षण सन्देश।',
    instructions_en: 'No action needed.',
    instructions_ne: 'केही गर्नु पर्दैन।',
    hazard: 'FLOOD',
    severity: 'HIGH',
    source_type: 'SIMULATED',
    source_name: 'Test',
    source_url: '',
    wards: [1],
    published_at: '2026-12-19T08:00:00Z',
    expires_at: '2026-12-19T12:00:00Z',
    supersedes: null,
    is_active: true,
    ...overrides,
  }
}
