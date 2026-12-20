/** Example API answers for tests. All SIMULATED or clearly fake. */
import type { Alert, EmergencyContact, RiskAssessment, SafetyGuideline } from '@/lib/types'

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

/** Defaults to the seeded national police number (real, with its real source). */
export function makeContact(overrides: Partial<EmergencyContact> = {}): EmergencyContact {
  return {
    id: 1,
    name_en: 'Nepal Police',
    name_ne: 'नेपाल प्रहरी',
    category: 'POLICE',
    phone: '100',
    ward: null,
    source_name: 'Ncell emergency services page',
    source_url: 'https://www.ncell.com.np/en/individual/emergency-services-information',
    verified_on: '2026-12-20',
    display_order: 10,
    ...overrides,
  }
}

export function makeGuideline(overrides: Partial<SafetyGuideline> = {}): SafetyGuideline {
  return {
    id: 1,
    hazard: 'FLOOD',
    phase: 'BEFORE',
    title_en: 'Know your way out',
    title_ne: 'सुरक्षित बाटो चिन्नुहोस्',
    body_en: 'Know the nearest safe higher place.',
    body_ne: 'नजिकको अग्लो सुरक्षित ठाउँ चिन्नुहोस्।',
    source_name: 'CB-DEWS prototype content (to be reviewed against official NDRRMA / Nepal Red Cross material)',
    source_url: '',
    is_prototype: true,
    order: 10,
    version: 1,
    updated_at: '2026-12-20T06:00:00Z',
    ...overrides,
  }
}
