import { useTranslation } from 'react-i18next'

import type { WardFeature } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Where the ward boundaries come from, with the attribution their licence asks for, e.g.
 * "Ward boundaries: OpenStreetMap (ODbL 1.0 - © OpenStreetMap contributors)". One line per
 * different source. SIMULATED (made-up) wards have no source and are not listed.
 */
export function BoundarySource({ wards, className }: { wards: WardFeature[]; className?: string }) {
  const { t } = useTranslation()
  const sources = new Map<string, WardFeature['properties']>()
  for (const ward of wards) {
    const p = ward.properties
    if (p.data_source !== 'SIMULATED' && p.source_name) sources.set(`${p.source_name}|${p.licence}`, p)
  }
  if (sources.size === 0) return null
  return (
    <div className={cn('flex flex-col gap-0.5 text-xs text-muted-foreground', className)} data-testid="boundary-source">
      {[...sources.values()].map((p) => (
        <p key={`${p.source_name}|${p.licence}`} className="!m-0">
          {t('boundaries.label')}:{' '}
          <a href={licenceLink(p)} target="_blank" rel="noreferrer">
            {t('boundaries.from', { source: p.source_name, licence: p.licence })}
          </a>
          {p.data_source === 'OPEN_DATA' && <> {t('boundaries.note')}</>}
        </p>
      ))}
    </div>
  )
}

/** OpenStreetMap asks for a link to its copyright page; other sources link to themselves. */
function licenceLink(p: WardFeature['properties']): string {
  return p.source_name === 'OpenStreetMap' ? 'https://www.openstreetmap.org/copyright' : p.source_url
}
