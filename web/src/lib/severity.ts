/**
 * How each level looks: colour + icon (+ the text label from the translations).
 * Colour is never shown alone, for colour-blind users and bright sunlight.
 * Same colours as the mobile app; hex values are in index.css (--color-sev-*).
 * Class names are written out in full so Tailwind can find them.
 */
import { CircleHelp, Info, OctagonAlert, OctagonX, TriangleAlert, type LucideIcon } from 'lucide-react'

import type { Level } from './types'

export interface SeverityStyle {
  icon: LucideIcon
  /** background + text colour, for badges */
  badge: string
  /** thick left border, for cards */
  edge: string
  /** hex fill for map polygons (Leaflet needs a colour value, not a class) */
  hex: string
  /** hex for thin lines and small icons on the map: the same colour, dark enough to see
      on the grey base map (plain yellow would vanish, so MODERATE uses a dark yellow) */
  stroke: string
}

export const SEVERITY_STYLES: Record<Level, SeverityStyle> = {
  LOW: { icon: Info, badge: 'bg-sev-low text-sev-low-fg', edge: 'border-l-sev-low', hex: '#2e7d32', stroke: '#2e7d32' },
  MODERATE: {
    icon: TriangleAlert,
    badge: 'bg-sev-moderate text-sev-moderate-fg',
    edge: 'border-l-sev-moderate',
    hex: '#ffd600',
    stroke: '#9a7b00',
  },
  HIGH: { icon: OctagonAlert, badge: 'bg-sev-high text-sev-high-fg', edge: 'border-l-sev-high', hex: '#ef6c00', stroke: '#e65100' },
  CRITICAL: {
    icon: OctagonX,
    badge: 'bg-sev-critical text-sev-critical-fg',
    edge: 'border-l-sev-critical',
    hex: '#c62828',
    stroke: '#c62828',
  },
  UNKNOWN: {
    icon: CircleHelp,
    badge: 'bg-sev-unknown text-sev-unknown-fg',
    edge: 'border-l-sev-unknown',
    hex: '#616161',
    stroke: '#424242',
  },
}

/** Worst first, as shown in the legend. */
export const LEVELS_FOR_LEGEND: Level[] = ['CRITICAL', 'HIGH', 'MODERATE', 'LOW', 'UNKNOWN']
