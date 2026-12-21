import { TriangleAlert } from 'lucide-react'
import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import { describedBy, Field, Textarea } from '@/components/ui/input'
import { cn } from '@/lib/utils'

import { reasonError, type Confirmation } from './confirmations'

/**
 * A modal "are you sure?" window that states the consequence before an action.
 * Uses the browser's own <dialog>: it traps keyboard focus, Escape closes it, and screen
 * readers announce it. A reason field appears when confirmation.needsReason is true (it may
 * stay empty when confirmation.reasonOptional is true).
 * children: extra fields shown above the reason (e.g. "duplicate of report #").
 */
export function ConfirmDialog({
  confirmation,
  busy,
  error,
  onConfirm,
  onClose,
  children,
}: {
  confirmation: Confirmation
  busy: boolean
  error?: string | null
  onConfirm: (reason: string) => void
  onClose: () => void
  children?: ReactNode
}) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  const [reason, setReason] = useState('')
  const [showReasonError, setShowReasonError] = useState(false)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => dialog?.close()
  }, [])

  function submit(event: FormEvent) {
    event.preventDefault()
    if (confirmation.needsReason && !confirmation.reasonOptional && reasonError(reason)) {
      setShowReasonError(true)
      return
    }
    onConfirm(reason.trim())
  }

  const reasonMessage =
    showReasonError && reasonError(reason) ? (confirmation.reasonMissing ?? t('dashboard.confirm.reasonRequired')) : undefined
  return (
    <dialog
      ref={ref}
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-body`}
      onCancel={(event) => {
        event.preventDefault() // Escape: close through React so the state stays right
        if (!busy) onClose()
      }}
      className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-lg border border-border bg-card p-0 text-card-foreground shadow-xl backdrop:bg-slate-900/60"
    >
      <form onSubmit={submit} className="flex flex-col gap-4 p-5" noValidate>
        <h2 id={`${id}-title`} className="flex items-start gap-2 text-xl">
          <TriangleAlert aria-hidden="true" className={cn('mt-1 size-6 shrink-0', confirmation.danger ? 'text-destructive' : 'text-brand')} />
          {confirmation.title}
        </h2>
        <ul id={`${id}-body`} className="flex list-disc flex-col gap-2 pl-5" data-testid="confirm-consequences">
          {confirmation.consequences.map((line, i) => (
            <li key={line} className={cn(i === 0 && 'font-semibold')}>
              {line}
            </li>
          ))}
        </ul>
        {children}
        {confirmation.needsReason && (
          <Field
            id={`${id}-reason`}
            label={confirmation.reasonLabel ?? t('dashboard.confirm.reason')}
            hint={confirmation.reasonHint ?? t('dashboard.confirm.reasonHint')}
            error={reasonMessage}
          >
            <Textarea
              id={`${id}-reason`}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              required={!confirmation.reasonOptional}
              maxLength={confirmation.reasonOptional ? 500 : undefined}
              {...describedBy(`${id}-reason`, true, reasonMessage)}
            />
          </Field>
        )}
        {error && (
          <p role="alert" className="rounded-md border border-destructive/40 bg-red-50 p-3 font-semibold text-destructive">
            {error}
          </p>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onClose} disabled={busy} autoFocus>
            {t('dashboard.actions.keep')}
          </Button>
          <Button type="submit" disabled={busy} className={cn(confirmation.danger && 'bg-destructive hover:bg-red-800')}>
            {busy ? t('dashboard.actions.working') : confirmation.confirmLabel}
          </Button>
        </div>
      </form>
    </dialog>
  )
}
