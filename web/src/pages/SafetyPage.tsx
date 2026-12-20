import {
  ClipboardList,
  CloudRainWind,
  House,
  Mountain,
  PhoneCall,
  ShieldCheck,
  Siren,
  TriangleAlert,
  Waves,
  type LucideIcon,
} from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'

import { EmptyState, ErrorState, LoadingRegion } from '@/components/States'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { useGuidelines } from '@/lib/queries'
import { distinctSources, guidelinesByPhase, hazardsWithGuidelines } from '@/lib/safety'
import type { GuidelineHazard, GuidelinePhase } from '@/lib/types'
import { cn } from '@/lib/utils'

const ICONS: Record<GuidelineHazard, LucideIcon> = {
  FLOOD: Waves,
  LANDSLIDE: Mountain,
  HEAVY_RAIN: CloudRainWind,
  GENERAL: ShieldCheck,
}
const PHASE_ICONS: Record<GuidelinePhase, LucideIcon> = { BEFORE: ClipboardList, DURING: Siren, AFTER: House }

/** Public page: safety guidelines for one hazard (chosen with ?hazard=), before / during / after. */
export function SafetyPage() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const guidelines = useGuidelines()
  const [params, setParams] = useSearchParams()

  const all = guidelines.data ?? []
  const hazards = hazardsWithGuidelines(all)
  const asked = params.get('hazard') as GuidelineHazard | null
  const hazard = asked && hazards.includes(asked) ? asked : hazards[0]
  const phases = hazard ? guidelinesByPhase(all, hazard) : []
  const shown = phases.flatMap(([, items]) => items)
  const prototype = shown.some((g) => g.is_prototype)

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('safety.title')} · ${t('app.name')}`}</title>
      <div className="flex flex-col gap-2">
        <h1>{t('safety.title')}</h1>
        <p className="text-lg">{t('safety.intro')}</p>
        <p>
          <Link to="/contacts" className="inline-flex items-center gap-1.5 font-semibold text-red-800">
            <PhoneCall aria-hidden="true" className="size-4" />
            {t('safety.inDanger')}
          </Link>
        </p>
      </div>

      {guidelines.isPending && (
        <LoadingRegion className="flex flex-col gap-4">
          <Skeleton className="h-12" />
          <Skeleton className="h-64" />
        </LoadingRegion>
      )}
      {guidelines.isError && (
        <ErrorState message={t('safety.loadError')} error={guidelines.error} onRetry={() => void guidelines.refetch()} />
      )}
      {guidelines.data?.length === 0 && <EmptyState>{t('safety.empty')}</EmptyState>}

      {hazard && (
        <>
          <div role="group" aria-label={t('safety.chooseHazard')} className="flex flex-wrap gap-2">
            {hazards.map((h) => {
              const Icon = ICONS[h]
              const selected = h === hazard
              return (
                <button
                  key={h}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setParams({ hazard: h }, { replace: true })}
                  className={cn(
                    'inline-flex items-center gap-2 rounded-full border-2 px-4 py-2 font-semibold',
                    selected ? 'border-brand bg-brand text-white' : 'border-border bg-card hover:border-brand',
                  )}
                >
                  <Icon aria-hidden="true" className="size-5" />
                  {t(`safety.hazard.${h}`)}
                </button>
              )
            })}
          </div>

          {prototype && (
            <div role="note" className="flex items-start gap-3 rounded-lg border border-amber-400 bg-amber-50 p-4">
              <TriangleAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-amber-700" />
              <p>
                <strong>{t('safety.prototypeTitle')}.</strong> {t('safety.prototypeText')}
              </p>
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-3">
            {phases.map(([phase, items]) => {
              const PhaseIcon = PHASE_ICONS[phase]
              return (
                <section key={phase} aria-labelledby={`phase-${phase}`} className="flex flex-col gap-3">
                  <h2 id={`phase-${phase}`} className="flex items-center gap-2 text-xl">
                    <PhaseIcon aria-hidden="true" className="size-5 text-brand" />
                    {t(`safety.phase.${phase}`)}
                  </h2>
                  <ul className="flex flex-col gap-3">
                    {items.map((g) => (
                      <li key={g.id}>
                        <Card className="gap-2" data-testid="guideline">
                          <h3 className="text-lg leading-snug">{localized(g, 'title', language)}</h3>
                          <p>{localized(g, 'body', language)}</p>
                        </Card>
                      </li>
                    ))}
                  </ul>
                </section>
              )
            })}
          </div>

          <p className="text-sm text-muted-foreground">
            {t('safety.sources')}:{' '}
            {distinctSources(shown).map((source, index) => (
              <span key={source.name + source.url}>
                {index > 0 && '; '}
                {source.url ? (
                  <a href={source.url} target="_blank" rel="noreferrer">
                    {source.name}
                  </a>
                ) : (
                  source.name
                )}
              </span>
            ))}
          </p>
        </>
      )}
    </div>
  )
}
