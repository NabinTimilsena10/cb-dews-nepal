import type { UseQueryResult } from '@tanstack/react-query'
import { Map as MapIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { AlertCard } from '@/components/AlertCard'
import { BoundarySource } from '@/components/BoundarySource'
import { EmptyState, ErrorState, LoadingRegion } from '@/components/States'
import { StatusBanner } from '@/components/StatusBanner'
import { WardRiskCard } from '@/components/WardRiskCard'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { useActiveAlerts, useCurrentRisk, useWards } from '@/lib/queries'
import { byConcern, combinedLevel, isUrgent, riskByWard } from '@/lib/risk'
import type { Alert, RiskAssessment, WardCollection } from '@/lib/types'

export function HomePage() {
  const { t } = useTranslation()
  const risk = useCurrentRisk()
  const alerts = useActiveAlerts()
  const wards = useWards()

  const byWard = riskByWard(risk.data?.results ?? [])
  const overall = combinedLevel([...byWard.values()].flat().map((a) => a.level))
  // When something needs attention, the alerts come before the risk cards.
  const urgent = risk.data !== undefined && isUrgent(overall, alerts.data?.length ?? 0)

  const alertsSection = <AlertsSection key="alerts" alerts={alerts} wards={wards.data} />
  const riskSection = risk.isError ? null : <RiskSection key="risk" byWard={byWard} loading={risk.isPending} wards={wards.data} />

  return (
    <div className="flex flex-col gap-10">
      <title>{t('app.name')}</title>
      <h1 className="sr-only">{t('app.name')}</h1>

      {risk.isPending && (
        <LoadingRegion>
          <Skeleton className="h-40" />
        </LoadingRegion>
      )}
      {risk.isError && <ErrorState message={t('risk.loadError')} error={risk.error} onRetry={() => void risk.refetch()} />}
      {risk.data && <StatusBanner byWard={byWard} lastUpdated={risk.data.last_updated} alerts={alerts.data} />}

      {urgent ? [alertsSection, riskSection] : [riskSection, alertsSection]}
      <AboutSection />
    </div>
  )
}

function RiskSection({
  byWard,
  loading,
  wards,
}: {
  byWard: Map<number, RiskAssessment[]>
  loading: boolean
  wards: WardCollection | undefined
}) {
  const { t } = useTranslation()
  const demoWards = new Set(wards?.features.filter((w) => w.properties.data_source === 'SIMULATED').map((w) => w.id))
  const level = (assessments: RiskAssessment[]) => combinedLevel(assessments.map((a) => a.level))
  // Worst ward first.
  const sorted = [...byWard.entries()].sort(([idA, a], [idB, b]) => byConcern(level(a), level(b)) || idA - idB)

  return (
    <section aria-labelledby="risk-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="risk-title">{t('risk.title')}</h2>
        <p className="text-muted-foreground">{t('risk.intro')}</p>
      </div>

      {loading ? (
        <LoadingRegion className="grid gap-4 md:grid-cols-2">
          <Skeleton className="h-80" />
          <Skeleton className="h-80" />
        </LoadingRegion>
      ) : sorted.length === 0 ? (
        <EmptyState>{t('risk.emptyWards')}</EmptyState>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {sorted.map(([wardId, assessments]) => (
            <WardRiskCard key={wardId} assessments={assessments} isDemoWard={demoWards.has(wardId)} />
          ))}
        </div>
      )}
      {wards && <BoundarySource wards={wards.features} />}
    </section>
  )
}

function AlertsSection({ alerts, wards }: { alerts: UseQueryResult<Alert[]>; wards: WardCollection | undefined }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const wardName = new Map(wards?.features.map((w) => [w.id, localized(w.properties, 'name', language)]))

  return (
    <section aria-labelledby="alerts-title" className="flex scroll-mt-4 flex-col gap-4">
      <h2 id="alerts-title" className="scroll-mt-4">
        {t('alerts.title')}
      </h2>

      {alerts.isPending && (
        <LoadingRegion className="grid gap-4 md:grid-cols-2">
          <Skeleton className="h-60" />
          <Skeleton className="h-60" />
        </LoadingRegion>
      )}

      {alerts.isError && (
        <ErrorState message={t('alerts.loadError')} error={alerts.error} onRetry={() => void alerts.refetch()} />
      )}

      {alerts.data?.length === 0 && (
        <EmptyState>
          <p className="font-semibold text-foreground">{t('alerts.none')}</p>
          <p>{t('alerts.noneNote')}</p>
        </EmptyState>
      )}

      {alerts.data && alerts.data.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {alerts.data.map((alert) => (
            <AlertCard
              key={alert.id}
              alert={alert}
              wardNames={alert.wards.map((id) => wardName.get(id)).filter((name) => name !== undefined)}
            />
          ))}
        </div>
      )}
    </section>
  )
}

function AboutSection() {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="about-title">
      <Card className="gap-3 bg-brand-light/60">
        <h2 id="about-title">{t('about.title')}</h2>
        <p>{t('about.p1')}</p>
        <p>{t('about.p2')}</p>
        <p>{t('about.p3')}</p>
        <Link to="/map" className="inline-flex items-center gap-2 self-start font-semibold">
          <MapIcon aria-hidden="true" className="size-5" />
          {t('about.openMap')}
        </Link>
      </Card>
    </section>
  )
}
