/**
 * Sorting and grouping for the Safety and Emergency contacts pages (kept out of the pages
 * so it can be tested on its own).
 */
import type { EmergencyContact, GuidelineHazard, GuidelinePhase, SafetyGuideline } from './types'

/** The order hazards are offered in: the pilot's two hazards first. */
export const HAZARD_ORDER: GuidelineHazard[] = ['FLOOD', 'LANDSLIDE', 'HEAVY_RAIN', 'GENERAL']
/** Always before -> during -> after (not alphabetical). */
export const PHASE_ORDER: GuidelinePhase[] = ['BEFORE', 'DURING', 'AFTER']

/** Hazards that have at least one guideline, in HAZARD_ORDER. */
export function hazardsWithGuidelines(guidelines: SafetyGuideline[]): GuidelineHazard[] {
  return HAZARD_ORDER.filter((hazard) => guidelines.some((g) => g.hazard === hazard))
}

/** One hazard's guidelines by phase, each phase sorted by its order. Empty phases are left out. */
export function guidelinesByPhase(
  guidelines: SafetyGuideline[],
  hazard: GuidelineHazard,
): [GuidelinePhase, SafetyGuideline[]][] {
  return PHASE_ORDER.map((phase): [GuidelinePhase, SafetyGuideline[]] => [
    phase,
    guidelines.filter((g) => g.hazard === hazard && g.phase === phase).sort((a, b) => a.order - b.order || a.id - b.id),
  ]).filter(([, items]) => items.length > 0)
}

/** The different sources of a list, each named once (shown under the guidelines). */
export function distinctSources(items: { source_name: string; source_url: string }[]) {
  const seen = new Map<string, { name: string; url: string }>()
  for (const item of items) seen.set(item.source_name + item.source_url, { name: item.source_name, url: item.source_url })
  return [...seen.values()]
}

/** National numbers (ward = null) first, then each ward's own; each group in display order. */
export function splitContacts(contacts: EmergencyContact[]) {
  const sorted = [...contacts].sort((a, b) => a.display_order - b.display_order || a.id - b.id)
  const byWard = new Map<number, EmergencyContact[]>()
  for (const contact of sorted) {
    if (contact.ward !== null) byWard.set(contact.ward, [...(byWard.get(contact.ward) ?? []), contact])
  }
  return { national: sorted.filter((c) => c.ward === null), byWard }
}

/** A tel: link that works on phones: only digits and a leading + are kept ("061-123456" -> "tel:061123456"). */
export function telHref(phone: string): string {
  return `tel:${phone.replace(/[^\d+]/g, '')}`
}
