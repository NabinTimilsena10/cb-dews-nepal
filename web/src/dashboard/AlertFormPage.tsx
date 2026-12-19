import { ArrowLeft, Save } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useParams } from 'react-router'

import { useAuth } from '@/auth/context'
import { LoadingRegion } from '@/components/States'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { describedBy, Field, Input, Select, Textarea } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { localized, useLanguage } from '@/i18n'
import { ApiError } from '@/lib/api'
import { canChangeAlerts } from '@/lib/auth'
import { useWards } from '@/lib/queries'
import { cn } from '@/lib/utils'

import { ApiErrorState, useErrorText } from './ApiErrorState'
import {
  BILINGUAL_FIELDS,
  emptyForm,
  formFromAlert,
  HAZARDS,
  serverFieldName,
  SEVERITIES,
  SOURCE_TYPES_FOR_PEOPLE,
  toAlertInput,
  validateAlertForm,
  type AlertFormValues,
  type FormErrors,
} from './alertForm'
import { useAlertReview, useSaveAlert } from './queries'

/** /dashboard/alerts/new and /dashboard/alerts/<id>/edit (drafts only). */
export function AlertFormPage() {
  const { state } = useAuth()
  const params = useParams()
  const id = params.id ? Number(params.id) : undefined

  if (state.status === 'signedIn' && !canChangeAlerts(state.user.role)) return <Navigate to="/dashboard/alerts" replace />
  if (id === undefined) return <AlertForm initial={emptyForm()} />
  return <EditLoader id={id} key={id} />
}

function EditLoader({ id }: { id: number }) {
  const { t } = useTranslation()
  const review = useAlertReview(id)
  if (review.isPending)
    return (
      <LoadingRegion>
        <Skeleton className="h-96" />
      </LoadingRegion>
    )
  if (review.isError) return <ApiErrorState error={review.error} onRetry={() => void review.refetch()} />
  const { alert, allowed_actions: allowed } = review.data
  if (!allowed.includes('edit')) {
    return (
      <div className="flex flex-col gap-4">
        <p role="alert" className="rounded-md border border-amber-300 bg-amber-50 p-4 font-semibold text-amber-950">
          {t('dashboard.form.notDraft', { status: t(`dashboard.status.${alert.status}`) })}
        </p>
        <Link to={`/dashboard/alerts/${id}`}>{t('dashboard.review.back')}</Link>
      </div>
    )
  }
  return <AlertForm id={id} initial={formFromAlert(alert)} />
}

function AlertForm({ id, initial }: { id?: number; initial: AlertFormValues }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const navigate = useNavigate()
  const wards = useWards()
  const save = useSaveAlert(id)
  const errorText = useErrorText()
  const [values, setValues] = useState(initial)
  const [errors, setErrors] = useState<FormErrors>({})
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({})
  const [general, setGeneral] = useState<string | null>(null)
  const summary = useRef<HTMLDivElement>(null)
  const isAuto = initial.source_type === 'AUTO_THRESHOLD'

  function set<K extends keyof AlertFormValues>(key: K, value: AlertFormValues[K]) {
    setValues((v) => ({ ...v, [key]: value }))
    // Clear the field's message as soon as it is changed.
    setErrors((current) => without(current, key))
    setServerErrors((current) => without(current, key))
  }

  /** The message for a field: the form's own check first, then the server's answer. */
  function message(key: keyof AlertFormValues): string | undefined {
    const code = errors[key]
    return code ? t(`dashboard.form.errors.${code}`) : serverErrors[key]
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setGeneral(null)
    const found = validateAlertForm(values)
    setErrors(found)
    setServerErrors({})
    if (Object.keys(found).length > 0) {
      summary.current?.focus()
      return
    }
    try {
      const saved = await save.mutateAsync(toAlertInput(values))
      navigate(`/dashboard/alerts/${saved.id}`, { state: { saved: true } })
    } catch (error) {
      const fields: Record<string, string> = {}
      const other: string[] = []
      if (error instanceof ApiError) {
        for (const [field, text] of Object.entries(error.fieldErrors())) {
          const key = serverFieldName(field)
          if (key) fields[key] = text
          else other.push(text)
        }
      }
      setServerErrors(fields)
      setGeneral(other.join(' ') || (Object.keys(fields).length ? null : errorText(error, t('dashboard.form.failed'))))
      summary.current?.focus()
    }
  }

  const hasErrors = Object.keys(errors).length > 0 || Object.keys(serverErrors).length > 0 || general
  const title = id === undefined ? t('dashboard.form.newTitle') : t('dashboard.form.editTitle', { id })

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-6" data-testid="alert-form">
      <title>{`${title} · ${t('dashboard.title')}`}</title>
      <Link to={id === undefined ? '/dashboard/alerts' : `/dashboard/alerts/${id}`} className="inline-flex items-center gap-1 self-start font-semibold">
        <ArrowLeft aria-hidden="true" className="size-4" />
        {t('dashboard.form.back')}
      </Link>
      <div className="flex flex-col gap-1">
        <h1>{title}</h1>
        <p className="text-muted-foreground">{t('dashboard.form.intro')}</p>
      </div>

      <div ref={summary} tabIndex={-1} className="outline-none">
        {hasErrors && (
          <div role="alert" className="rounded-md border border-destructive/40 bg-red-50 p-4 text-destructive">
            <p className="font-semibold">{t('dashboard.form.errorSummary')}</p>
            {general && <p>{general}</p>}
          </div>
        )}
      </div>

      <Card>
        <h2 className="text-lg">{t('dashboard.form.content')}</h2>
        {BILINGUAL_FIELDS.map((field) => (
          <div key={field} className="grid gap-4 md:grid-cols-2">
            {(['en', 'ne'] as const).map((lang) => {
              const key = `${field}_${lang}` as const
              const fieldId = `alert-${key}`
              const error = message(key)
              const label = `${t(`dashboard.form.${field}Field`)} (${lang === 'en' ? t('dashboard.form.english') : t('dashboard.form.nepali')})`
              const Control = field === 'title' ? Input : Textarea
              return (
                <Field key={key} id={fieldId} label={label} error={error}>
                  <Control
                    id={fieldId}
                    name={key}
                    lang={lang}
                    value={values[key]}
                    maxLength={field === 'title' ? 200 : undefined}
                    onChange={(e: { target: { value: string } }) => set(key, e.target.value)}
                    {...describedBy(fieldId, false, error)}
                  />
                </Field>
              )
            })}
          </div>
        ))}
      </Card>

      <Card>
        <h2 className="text-lg">{t('dashboard.form.classification')}</h2>
        <div className="grid gap-4 md:grid-cols-2">
          <Field id="alert-hazard" label={t('dashboard.form.hazard')}>
            <Select id="alert-hazard" name="hazard" value={values.hazard} onChange={(e) => set('hazard', e.target.value)}>
              {HAZARDS.map((h) => (
                <option key={h} value={h}>{t(`hazard.${h}`)}</option>
              ))}
            </Select>
          </Field>
          <Field id="alert-severity" label={t('dashboard.form.severity')}>
            <Select id="alert-severity" name="severity" value={values.severity} onChange={(e) => set('severity', e.target.value)}>
              {SEVERITIES.map((s) => (
                <option key={s} value={s}>{t(`level.${s}`)}</option>
              ))}
            </Select>
          </Field>
        </div>
      </Card>

      <Card>
        <h2 className="text-lg">{t('dashboard.form.source')}</h2>
        <Field
          id="alert-source-type"
          label={t('dashboard.form.sourceType')}
          hint={isAuto ? t('dashboard.form.autoLocked') : t('dashboard.form.sourceTypeHint')}
          error={message('source_type')}
        >
          <Select
            id="alert-source-type"
            name="source_type"
            value={values.source_type}
            disabled={isAuto}
            onChange={(e) => set('source_type', e.target.value)}
            {...describedBy('alert-source-type', true, message('source_type'))}
          >
            {(isAuto ? ['AUTO_THRESHOLD'] : SOURCE_TYPES_FOR_PEOPLE).map((s) => (
              <option key={s} value={s}>{t(`dashboard.form.sourceTypes.${s as 'ADMIN'}`)}</option>
            ))}
          </Select>
        </Field>
        <div className="grid gap-4 md:grid-cols-2">
          <Field id="alert-source-name" label={t('dashboard.form.sourceName')} hint={t('dashboard.form.sourceNameHint')} error={message('source_name')}>
            <Input
              id="alert-source-name"
              name="source_name"
              value={values.source_name}
              required={values.source_type === 'OFFICIAL'}
              onChange={(e) => set('source_name', e.target.value)}
              {...describedBy('alert-source-name', true, message('source_name'))}
            />
          </Field>
          <Field id="alert-source-url" label={t('dashboard.form.sourceUrl')} hint={t('dashboard.form.sourceUrlHint')} error={message('source_url')}>
            <Input
              id="alert-source-url"
              name="source_url"
              type="url"
              inputMode="url"
              placeholder="https://"
              value={values.source_url}
              required={values.source_type === 'OFFICIAL'}
              onChange={(e) => set('source_url', e.target.value)}
              {...describedBy('alert-source-url', true, message('source_url'))}
            />
          </Field>
        </div>
      </Card>

      <Card>
        <h2 className="text-lg">{t('dashboard.form.whereWhen')}</h2>
        <fieldset aria-describedby="alert-wards-hint alert-wards-error" className="flex flex-col gap-2">
          <legend className="font-semibold">{t('dashboard.form.wards')}</legend>
          <p id="alert-wards-hint" className="text-sm text-muted-foreground">{t('dashboard.form.wardsHint')}</p>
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
                    className={cn(
                      'flex min-h-11 cursor-pointer items-center gap-2 rounded-md border px-3 py-2',
                      checked ? 'border-brand bg-secondary' : 'border-border bg-card',
                    )}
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
          {message('wards') && (
            <p id="alert-wards-error" className="text-sm font-semibold text-destructive">{message('wards')}</p>
          )}
        </fieldset>
        <Field id="alert-expires" label={t('dashboard.form.expires')} hint={t('dashboard.form.expiresHint')} error={message('expires_local')} className="max-w-sm">
          <Input
            id="alert-expires"
            name="expires_local"
            type="datetime-local"
            value={values.expires_local}
            onChange={(e) => set('expires_local', e.target.value)}
            {...describedBy('alert-expires', true, message('expires_local'))}
          />
        </Field>
      </Card>

      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="lg" disabled={save.isPending}>
          <Save aria-hidden="true" />
          {save.isPending ? t('dashboard.form.saving') : t('dashboard.form.save')}
        </Button>
      </div>
    </form>
  )
}

/** A copy of the object without one key. */
function without<T extends object>(object: T, key: string): T {
  const copy = { ...object }
  delete copy[key as keyof T]
  return copy
}
