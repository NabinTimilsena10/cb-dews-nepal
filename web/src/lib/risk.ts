/** Small rules about risk levels, kept apart from the pages so they can be tested. */
import type { Level, RiskAssessment } from './types'

/**
 * Order used to combine several hazards into ONE colour for a ward on the map.
 * UNKNOWN ranks above LOW on purpose: if flood is LOW but landslide has no data, the ward
 * must not look safe (green). Any real warning level (MODERATE and up) still wins.
 */
const MAP_RANK: Record<Level, number> = { LOW: 0, UNKNOWN: 1, MODERATE: 2, HIGH: 3, CRITICAL: 4 }

export function combinedLevel(levels: Level[]): Level {
  if (levels.length === 0) return 'UNKNOWN'
  return levels.reduce((worst, level) => (MAP_RANK[level] > MAP_RANK[worst] ? level : worst))
}

/** The current assessments grouped by ward id. */
export function riskByWard(results: RiskAssessment[]): Map<number, RiskAssessment[]> {
  const byWard = new Map<number, RiskAssessment[]>()
  for (const assessment of results) {
    byWard.set(assessment.ward, [...(byWard.get(assessment.ward) ?? []), assessment])
  }
  return byWard
}

/** Everything on the page shown as worst-first: CRITICAL, HIGH, MODERATE, UNKNOWN, LOW. */
export function byConcern(a: Level, b: Level): number {
  return MAP_RANK[b] - MAP_RANK[a]
}

/** The worse of two levels, by the same order as the map (UNKNOWN above LOW). */
export function worseLevel(a: Level, b: Level): Level {
  return combinedLevel([a, b])
}

/**
 * The home page is "urgent" when any ward is HIGH or CRITICAL, or any alert is active.
 * Then the status banner is shown in full colour and the alerts come before the risk cards.
 */
export function isUrgent(overall: Level, activeAlerts: number): boolean {
  return overall === 'HIGH' || overall === 'CRITICAL' || activeAlerts > 0
}

/** Names of the wards whose combined level equals the given level (for the banner). */
export function wardsAtLevel(byWard: Map<number, RiskAssessment[]>, level: Level, name: (a: RiskAssessment) => string): string[] {
  return [...byWard.values()]
    .filter((assessments) => combinedLevel(assessments.map((a) => a.level)) === level)
    .map((assessments) => name(assessments[0]))
}
