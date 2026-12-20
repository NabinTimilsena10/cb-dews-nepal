import { Ambulance, Flame, Phone, PhoneCall, Shield, Siren, TrafficCone, type LucideIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { EmptyState, ErrorState, LoadingRegion } from '@/components/States'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { formatDate, toDevanagariDigits } from '@/lib/format'
import { useContacts, useWards } from '@/lib/queries'
import { splitContacts, telHref } from '@/lib/safety'
import type { ContactCategory, EmergencyContact } from '@/lib/types'

const ICONS: Record<ContactCategory, LucideIcon> = {
  POLICE: Shield,
  FIRE: Flame,
  AMBULANCE: Ambulance,
  DISASTER: Siren,
  TRAFFIC: TrafficCone,
  OTHER: Phone,
}

/** Public page: emergency numbers with tap-to-call links, each with its source and check date. */
export function ContactsPage() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const contacts = useContacts()
  const wards = useWards()
  const { national, byWard } = splitContacts(contacts.data ?? [])
  const wardName = (id: number) => {
    const ward = wards.data?.features.find((w) => w.id === id)
    return ward ? localized(ward.properties, 'name', language) : `#${id}`
  }

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('contacts.title')} · ${t('app.name')}`}</title>
      <div className="flex flex-col gap-2">
        <h1>{t('contacts.title')}</h1>
        <p className="text-lg">{t('contacts.intro')}</p>
      </div>

      {contacts.isPending && (
        <LoadingRegion className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
        </LoadingRegion>
      )}
      {contacts.isError && (
        <ErrorState message={t('contacts.loadError')} error={contacts.error} onRetry={() => void contacts.refetch()} />
      )}
      {contacts.data?.length === 0 && <EmptyState>{t('contacts.empty')}</EmptyState>}

      {national.length > 0 && (
        <section aria-labelledby="national-title" className="flex flex-col gap-3">
          <h2 id="national-title">{t('contacts.national')}</h2>
          <ContactGrid contacts={national} />
        </section>
      )}
      {[...byWard.entries()].map(([wardId, list]) => (
        <section key={wardId} aria-labelledby={`ward-${wardId}-title`} className="flex flex-col gap-3">
          <h2 id={`ward-${wardId}-title`}>{t('contacts.ward', { ward: wardName(wardId) })}</h2>
          <ContactGrid contacts={list} />
        </section>
      ))}

      {contacts.data && <p className="text-muted-foreground">{t('contacts.localLater')}</p>}
    </div>
  )
}

function ContactGrid({ contacts }: { contacts: EmergencyContact[] }) {
  return (
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {contacts.map((contact) => (
        <li key={contact.id}>
          <ContactCard contact={contact} />
        </li>
      ))}
    </ul>
  )
}

export function ContactCard({ contact }: { contact: EmergencyContact }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const Icon = ICONS[contact.category]
  const name = localized(contact, 'name', language)
  const phone = language === 'ne' ? toDevanagariDigits(contact.phone) : contact.phone

  return (
    <Card className="h-full gap-3" data-testid="contact-card">
      <div className="flex items-start gap-3">
        <span title={t(`contacts.category.${contact.category}`)} className="flex size-10 shrink-0 items-center justify-center rounded-full bg-brand/10 text-brand">
          <Icon aria-hidden="true" className="size-5" />
        </span>
        <h3 className="self-center text-lg leading-snug">{name}</h3>
      </div>
      <a
        href={telHref(contact.phone)}
        aria-label={t('contacts.callLabel', { name, phone: contact.phone })}
        className="flex items-center justify-center gap-2 rounded-md bg-red-700 px-4 py-3 text-2xl font-bold text-white no-underline shadow-sm hover:bg-red-800 hover:no-underline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-red-800"
      >
        <PhoneCall aria-hidden="true" className="size-6" />
        {t('contacts.call', { phone })}
      </a>
      <p className="mt-auto text-sm text-muted-foreground">
        {t('contacts.verifiedOn', { date: formatDate(contact.verified_on, language) })}
        {' · '}
        {t('contacts.source')}:{' '}
        <a href={contact.source_url} target="_blank" rel="noreferrer">
          {contact.source_name}
        </a>
      </p>
    </Card>
  )
}
