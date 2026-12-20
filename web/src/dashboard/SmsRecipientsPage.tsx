import { FlaskConical, MessageSquareText, Pencil, Power, PowerOff, Save, UserPlus, X } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate } from 'react-router'

import { useAuth } from '@/auth/context'
import { EmptyState, LoadingRegion } from '@/components/States'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { describedBy, Field, Input, Select } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { ApiError } from '@/lib/api'
import { canChangeAlerts } from '@/lib/auth'
import { formatDate, formatNumber } from '@/lib/format'
import { useWards } from '@/lib/queries'
import { cn } from '@/lib/utils'

import { ApiErrorState, useErrorText } from './ApiErrorState'
import { useOverview, useSaveSmsRecipient, useSmsRecipients } from './queries'
import {
  emptySmsForm,
  formFromRecipient,
  smsServerField,
  toSmsRecipientInput,
  validateSmsForm,
  type SmsFormErrors,
  type SmsRecipientFormValues,
} from './smsRecipientForm'
import type { SmsRecipient } from './types'

/**
 * /dashboard/sms-recipients (AUTHORITY and ADMIN only: phone numbers are personal data).
 * List, add, edit and switch off the people who get alerts by SMS. Nobody is deleted, so the
 * delivery history stays complete.
 */
export function SmsRecipientsPage() {
  const { state } = useAuth()
  if (state.status === 'signedIn' && !canChangeAlerts(state.user.role)) return <Navigate to="/dashboard" replace />
  return <SmsRecipients />
}

/** Which form is open: none, "new", or the recipient being edited. */
type Editing = null | 'new' | SmsRecipient

function SmsRecipients() {
  const { t } = useTranslation()
  const recipients = useSmsRecipients()
  const [editing, setEditing] = useState<Editing>(null)
  const [notice, setNotice] = useState<string | null>(null)

  function open(target: Editing) {
    setNotice(null)
    setEditing(target)
  }

  return (
    <div className="flex flex-col gap-6">
      <title>{`${t('dashboard.sms.title')} · ${t('dashboard.title')}`}</title>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex max-w-3xl flex-col gap-1">
          <h1>{t('dashboard.sms.title')}</h1>
          <p className="text-muted-foreground">{t('dashboard.sms.intro')}</p>
        </div>
        {editing === null && (
          <Button onClick={() => open('new')}>
            <UserPlus aria-hidden="true" />
            {t('dashboard.sms.add')}
          </Button>
        )}
      </div>
      <ProviderNote />
      <p role="status" className={cn(notice ? 'rounded-md border border-sev-low/40 bg-sev-low/10 px-4 py-3 font-semibold' : 'sr-only')}>
        {notice}
      </p>
      {editing !== null && (
        <RecipientForm
          key={editing === 'new' ? 'new' : editing.id}
          recipient={editing === 'new' ? undefined : editing}
          onDone={(message) => {
            setEditing(null)
            setNotice(message)
          }}
        />
      )}
      {recipients.isPending ? (
        <LoadingRegion>
          <Skeleton className="h-48" />
        </LoadingRegion>
      ) : recipients.isError ? (
        <ApiErrorState error={recipients.error} onRetry={() => void recipients.refetch()} />
      ) : recipients.data.length === 0 ? (
        <EmptyState>
          <p>{t('dashboard.sms.none')}</p>
        </EmptyState>
      ) : (
        <RecipientTable recipients={recipients.data} onEdit={open} onNotice={setNotice} />
      )}
    </div>
  )
}

/** Says plainly whether SMS are really sent (provider) and the SIMULATED safety rule. */
function ProviderNote() {
  const { t } = useTranslation()
  const overview = useOverview()
  const provider = overview.data?.sms_24h.provider
  return (
    <Card className="gap-2 border-sky-200 bg-sky-50 text-sky-950" data-testid="sms-provider-note">
      <p className="flex items-start gap-2 text-sm">
        <MessageSquareText aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <span>
          {provider === undefined ? null : provider === 'console' ? t('dashboard.sms.providerConsole') : t('dashboard.sms.providerReal', { provider })}
        </span>
      </p>
      <p className="flex items-start gap-2 text-sm">
        <FlaskConical aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <span>{t('dashboard.sms.simulatedRule')}</span>
      </p>
    </Card>
  )
}

function TestBadge() {
  const { t } = useTranslation()
  return (
    <Badge data-testid="sms-test-badge" title={t('dashboard.sms.testHint')} className="border-dashed border-violet-600 bg-violet-50 text-violet-900">
      <FlaskConical aria-hidden="true" />
      {t('dashboard.sms.testBadge')}
    </Badge>
  )
}

function RecipientTable({
  recipients,
  onEdit,
  onNotice,
}: {
  recipients: SmsRecipient[]
  onEdit: (r: SmsRecipient) => void
  onNotice: (message: string) => void
}) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const wards = useWards()
  const save = useSaveSmsRecipient()
  const errorText = useErrorText()
  const wardName = (id: number) => {
    const ward = wards.data?.features.find((w) => Number(w.id) === id)
    return ward ? localized(ward.properties, 'name', language) : `#${id}`
  }
  const active = recipients.filter((r) => r.is_active).length

  async function toggle(r: SmsRecipient) {
    try {
      await save.mutateAsync({ id: r.id, input: { is_active: !r.is_active } })
      onNotice(t(r.is_active ? 'dashboard.sms.switchedOff' : 'dashboard.sms.switchedOn', { name: r.name }))
    } catch (error) {
      onNotice(errorText(error, t('dashboard.actions.failed')))
    }
  }

  return (
    <Card className="gap-3" data-testid="sms-recipients">
      <CardHeader>
        <h2>{t('dashboard.sms.count', { count: active, n: formatNumber(active, language) })}</h2>
      </CardHeader>
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="border-b border-border text-muted-foreground">
            <tr>
              <th scope="col" className="py-2 pr-3">{t('dashboard.sms.name')}</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.sms.phone')}</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.sms.language')}</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.sms.wards')}</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.sms.consent')}</th>
              <th scope="col" className="py-2 pr-3">{t('dashboard.sms.state')}</th>
              <th scope="col" className="py-2"><span className="sr-only">{t('dashboard.sms.actions')}</span></th>
            </tr>
          </thead>
          <tbody>
            {recipients.map((r) => (
              <tr key={r.id} className={cn('border-b border-border align-top last:border-0', !r.is_active && 'text-muted-foreground')}>
                <th scope="row" className="py-3 pr-3 font-normal">
                  <span className="flex flex-wrap items-center gap-2 font-semibold">
                    {r.name}
                    {r.is_test && <TestBadge />}
                  </span>
                  {r.role_note && <span className="block text-muted-foreground">{r.role_note}</span>}
                </th>
                <td className="py-3 pr-3 font-mono whitespace-nowrap">{r.phone}</td>
                <td className="py-3 pr-3">{t(`dashboard.sms.languages.${r.language}`)}</td>
                <td className="py-3 pr-3">{r.wards.map(wardName).join(', ')}</td>
                <td className="py-3 pr-3 whitespace-nowrap">{formatDate(r.consent_given_on, language)}</td>
                <td className="py-3 pr-3">
                  <StateBadge active={r.is_active} />
                </td>
                <td className="py-2">
                  <RowButtons recipient={r} busy={save.isPending} onEdit={onEdit} onToggle={toggle} className="justify-end" />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {/* Phones: one card per person instead of a wide table. */}
      <ul className="flex flex-col gap-3 md:hidden">
        {recipients.map((r) => (
          <li key={r.id} className={cn('flex flex-col gap-2 rounded-md border border-border p-3', !r.is_active && 'bg-muted text-muted-foreground')}>
            <span className="flex flex-wrap items-center gap-2 font-semibold">
              {r.name}
              {r.is_test && <TestBadge />}
              <StateBadge active={r.is_active} />
            </span>
            {r.role_note && <span className="text-sm text-muted-foreground">{r.role_note}</span>}
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
              <dt className="text-muted-foreground">{t('dashboard.sms.phone')}</dt>
              <dd className="font-mono">{r.phone}</dd>
              <dt className="text-muted-foreground">{t('dashboard.sms.language')}</dt>
              <dd>{t(`dashboard.sms.languages.${r.language}`)}</dd>
              <dt className="text-muted-foreground">{t('dashboard.sms.wards')}</dt>
              <dd>{r.wards.map(wardName).join(', ')}</dd>
              <dt className="text-muted-foreground">{t('dashboard.sms.consent')}</dt>
              <dd>{formatDate(r.consent_given_on, language)}</dd>
            </dl>
            <RowButtons recipient={r} busy={save.isPending} onEdit={onEdit} onToggle={toggle} />
          </li>
        ))}
      </ul>
    </Card>
  )
}

function StateBadge({ active }: { active: boolean }) {
  const { t } = useTranslation()
  return (
    <Badge className={active ? 'border-sev-low/50 bg-sev-low/10 text-foreground' : 'border-border bg-muted text-muted-foreground'}>
      {active ? t('dashboard.sms.active') : t('dashboard.sms.inactive')}
    </Badge>
  )
}

function RowButtons({
  recipient: r,
  busy,
  onEdit,
  onToggle,
  className,
}: {
  recipient: SmsRecipient
  busy: boolean
  onEdit: (r: SmsRecipient) => void
  onToggle: (r: SmsRecipient) => Promise<void>
  className?: string
}) {
  const { t } = useTranslation()
  return (
    <span className={cn('flex flex-wrap gap-2', className)}>
      <Button variant="outline" size="sm" onClick={() => onEdit(r)} aria-label={t('dashboard.sms.editNamed', { name: r.name })}>
        <Pencil aria-hidden="true" />
        {t('dashboard.sms.edit')}
      </Button>
      <Button
        variant="outline"
        size="sm"
        disabled={busy}
        onClick={() => void onToggle(r)}
        aria-label={t(r.is_active ? 'dashboard.sms.switchOffNamed' : 'dashboard.sms.switchOnNamed', { name: r.name })}
      >
        {r.is_active ? <PowerOff aria-hidden="true" /> : <Power aria-hidden="true" />}
        {r.is_active ? t('dashboard.sms.switchOff') : t('dashboard.sms.switchOn')}
      </Button>
    </span>
  )
}

function RecipientForm({ recipient, onDone }: { recipient?: SmsRecipient; onDone: (message: string) => void }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const wards = useWards()
  const save = useSaveSmsRecipient()
  const errorText = useErrorText()
  const [values, setValues] = useState<SmsRecipientFormValues>(recipient ? formFromRecipient(recipient) : emptySmsForm())
  const [errors, setErrors] = useState<SmsFormErrors>({})
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({})
  const [general, setGeneral] = useState<string | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)

  function set<K extends keyof SmsRecipientFormValues>(key: K, value: SmsRecipientFormValues[K]) {
    setValues((v) => ({ ...v, [key]: value }))
    // Clear the field's message as soon as it is changed.
    setErrors((current) => without(current, key))
    setServerErrors((current) => without(current, key))
  }

  function message(key: keyof SmsRecipientFormValues): string | undefined {
    const code = errors[key]
    return code ? t(`dashboard.sms.errors.${code}`) : serverErrors[key]
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setGeneral(null)
    const found = validateSmsForm(values)
    setErrors(found)
    setServerErrors({})
    if (Object.keys(found).length > 0) {
      heading.current?.focus()
      return
    }
    try {
      const saved = await save.mutateAsync({ id: recipient?.id, input: toSmsRecipientInput(values) })
      onDone(t(recipient ? 'dashboard.sms.saved' : 'dashboard.sms.added', { name: saved.name }))
    } catch (error) {
      const fields: Record<string, string> = {}
      const other: string[] = []
      if (error instanceof ApiError) {
        for (const [field, text] of Object.entries(error.fieldErrors())) {
          const key = smsServerField(field)
          if (key) fields[key] = text
          else other.push(text)
        }
      }
      setServerErrors(fields)
      setGeneral(other.join(' ') || (Object.keys(fields).length ? null : errorText(error, t('dashboard.sms.failed'))))
      heading.current?.focus()
    }
  }

  const hasErrors = Object.keys(errors).length > 0 || Object.keys(serverErrors).length > 0 || general
  const title = recipient ? t('dashboard.sms.editTitle', { name: recipient.name }) : t('dashboard.sms.addTitle')

  return (
    <Card className="gap-4" data-testid="sms-recipient-form">
      <form onSubmit={submit} noValidate className="flex flex-col gap-4">
        <h2 ref={heading} tabIndex={-1} className="text-lg outline-none">{title}</h2>
        {hasErrors && (
          <p className="rounded-md border border-destructive/50 bg-destructive/5 px-3 py-2 text-sm font-semibold text-destructive">
            {general ?? t('dashboard.sms.fixErrors')}
          </p>
        )}
        <div className="grid gap-4 md:grid-cols-2">
          <Field id="sms-name" label={t('dashboard.sms.name')} error={message('name')}>
            <Input id="sms-name" name="name" autoComplete="off" value={values.name} onChange={(e) => set('name', e.target.value)} {...describedBy('sms-name', false, message('name'))} />
          </Field>
          <Field id="sms-phone" label={t('dashboard.sms.phone')} hint={t('dashboard.sms.phoneHint')} error={message('phone')}>
            <Input
              id="sms-phone"
              name="phone"
              type="tel"
              inputMode="tel"
              autoComplete="off"
              placeholder="98XXXXXXXX"
              value={values.phone}
              onChange={(e) => set('phone', e.target.value)}
              {...describedBy('sms-phone', true, message('phone'))}
            />
          </Field>
          <Field id="sms-language" label={t('dashboard.sms.language')} hint={t('dashboard.sms.languageHint')} error={message('language')}>
            <Select
              id="sms-language"
              name="language"
              value={values.language}
              onChange={(e) => set('language', e.target.value as 'ne' | 'en')}
              {...describedBy('sms-language', true, message('language'))}
            >
              <option value="ne">{t('dashboard.sms.languages.ne')}</option>
              <option value="en">{t('dashboard.sms.languages.en')}</option>
            </Select>
          </Field>
          <Field id="sms-role" label={t('dashboard.sms.role')} hint={t('dashboard.sms.roleHint')} error={message('role_note')}>
            <Input id="sms-role" name="role_note" value={values.role_note} onChange={(e) => set('role_note', e.target.value)} {...describedBy('sms-role', true, message('role_note'))} />
          </Field>
        </div>
        <fieldset aria-describedby="sms-wards-error" className="flex flex-col gap-2">
          <legend className="font-semibold">{t('dashboard.sms.wards')}</legend>
          {wards.isPending ? (
            <Skeleton className="h-11" />
          ) : (
            <div className="flex flex-wrap gap-2">
              {wards.data?.features.map((ward) => {
                const wardId = Number(ward.id)
                const checked = values.wards.includes(wardId)
                return (
                  <label
                    key={ward.id}
                    className={cn('flex min-h-11 cursor-pointer items-center gap-2 rounded-md border px-3 py-2', checked ? 'border-brand bg-secondary' : 'border-border bg-card')}
                  >
                    <input
                      type="checkbox"
                      name="wards"
                      value={ward.id}
                      checked={checked}
                      className="size-5 accent-brand"
                      onChange={() => set('wards', checked ? values.wards.filter((w) => w !== wardId) : [...values.wards, wardId])}
                    />
                    {localized(ward.properties, 'name', language)}
                  </label>
                )
              })}
            </div>
          )}
          {message('wards') && <p id="sms-wards-error" className="text-sm font-semibold text-destructive">{message('wards')}</p>}
        </fieldset>
        <div className="grid gap-4 md:grid-cols-2">
          <Field id="sms-consent" label={t('dashboard.sms.consent')} hint={t('dashboard.sms.consentHint')} error={message('consent_given_on')}>
            <Input
              id="sms-consent"
              name="consent_given_on"
              type="date"
              value={values.consent_given_on}
              onChange={(e) => set('consent_given_on', e.target.value)}
              {...describedBy('sms-consent', true, message('consent_given_on'))}
            />
          </Field>
          <div className="flex flex-col gap-1.5">
            <label className="flex min-h-11 cursor-pointer items-start gap-2 rounded-md border border-border bg-card px-3 py-2.5">
              <input
                type="checkbox"
                name="is_test"
                checked={values.is_test}
                className="mt-0.5 size-5 accent-brand"
                onChange={(e) => set('is_test', e.target.checked)}
                aria-describedby="sms-test-hint"
              />
              <span className="flex flex-col gap-0.5">
                <span className="font-semibold">{t('dashboard.sms.isTest')}</span>
                <span id="sms-test-hint" className="text-sm text-muted-foreground">{t('dashboard.sms.isTestHint')}</span>
              </span>
            </label>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={save.isPending}>
            <Save aria-hidden="true" />
            {save.isPending ? t('dashboard.form.saving') : recipient ? t('dashboard.sms.save') : t('dashboard.sms.addSubmit')}
          </Button>
          <Button type="button" variant="outline" onClick={() => onDone('')}>
            <X aria-hidden="true" />
            {t('dashboard.sms.close')}
          </Button>
        </div>
      </form>
    </Card>
  )
}

/** A copy of the object without one key. */
function without<T extends object>(object: T, key: string): T {
  const copy = { ...object }
  delete (copy as Record<string, unknown>)[key]
  return copy
}
