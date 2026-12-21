/**
 * What each confirmation dialog says before Approve, Publish or Cancel: the consequence in
 * plain words, e.g. "This will reach 3 phones (push) and 2 SMS recipients (3 SMS parts) in
 * Demo Ward A."
 * Pure functions (t is passed in), so the wording rules are unit tested.
 */
import type { TFunction } from 'i18next'

import { localized, type Language } from '@/i18n'
import { formatDateTime, formatNumber } from '@/lib/format'

import type { AlertReview, IngestionRun, StatusAction } from './types'

export interface Confirmation {
  title: string
  /** One sentence per consequence, most important first. */
  consequences: string[]
  confirmLabel: string
  /** Cancel needs a written reason (kept in the audit log). */
  needsReason: boolean
  /** Show the text field, but it may stay empty (e.g. the note when acknowledging a failed download). */
  reasonOptional?: boolean
  /** Red confirm button for actions that cannot be undone and reach people. */
  danger: boolean
  /** Wording of the required text field, when it is not "Reason for cancelling" (report notes). */
  reasonLabel?: string
  reasonHint?: string
  reasonMissing?: string
}

export function wardNames(review: AlertReview, language: Language): string {
  return review.wards.map((ward) => localized(ward, 'name', language)).join(', ')
}

export function confirmationFor(action: StatusAction, review: AlertReview, language: Language, t: TFunction): Confirmation {
  const { alert } = review
  const wards = wardNames(review, language)
  const simulated = alert.source_type === 'SIMULATED'

  if (action === 'approve') {
    return {
      title: t('dashboard.confirm.approveTitle'),
      consequences: [t('dashboard.confirm.approveNotSent'), t('dashboard.confirm.approveLocked')],
      confirmLabel: t('dashboard.actions.approve'),
      needsReason: false,
      danger: false,
    }
  }

  if (action === 'publish') {
    const devices = review.target_devices.total
    const sms = review.target_sms
    const n = (value: number) => formatNumber(value, language)
    const reach =
      devices > 0 || sms.total > 0
        ? t('dashboard.confirm.publishReach', {
            wards,
            push: t('dashboard.confirm.phonesPush', { count: devices, n: n(devices) }),
            sms: t('dashboard.confirm.smsRecipients', {
              count: sms.total,
              n: n(sms.total),
              parts: t('dashboard.confirm.smsParts', { count: sms.parts, n: n(sms.parts) }),
            }),
          })
        : t('dashboard.confirm.publishNobody', { wards })
    return {
      title: t('dashboard.confirm.publishTitle'),
      consequences: [
        reach,
        ...(simulated && sms.test_only ? [t('dashboard.confirm.publishSmsTestOnly')] : []),
        t('dashboard.confirm.publishPublic', { time: formatDateTime(alert.expires_at, language) }),
        simulated ? t('dashboard.confirm.publishSimulated') : t('dashboard.confirm.publishReal'),
      ],
      confirmLabel: t('dashboard.actions.publish'),
      needsReason: false,
      danger: !simulated,
    }
  }

  return {
    title: t('dashboard.confirm.cancelTitle'),
    consequences: [
      alert.status === 'PUBLISHED' ? t('dashboard.confirm.cancelPublished', { wards }) : t('dashboard.confirm.cancelUnpublished'),
      t('dashboard.confirm.cancelFinal'),
    ],
    confirmLabel: t('dashboard.actions.cancel'),
    needsReason: true,
    danger: true,
  }
}

/** The cancel reason: required, not just spaces. Returns an error code or null. */
export function reasonError(reason: string): 'required' | null {
  return reason.trim() ? null : 'required'
}

/** Before acknowledging a failed download: what it does, and what it does not do. */
export function acknowledgeConfirmation(run: IngestionRun, language: Language, t: TFunction): Confirmation {
  return {
    title: t('dashboard.acknowledge.title', { time: formatDateTime(run.started_at, language) }),
    consequences: [t('dashboard.acknowledge.moves'), t('dashboard.acknowledge.kept'), t('dashboard.acknowledge.notFixed')],
    confirmLabel: t('dashboard.acknowledge.action'),
    needsReason: true,
    reasonOptional: true,
    danger: false,
    reasonLabel: t('dashboard.acknowledge.noteLabel'),
    reasonHint: t('dashboard.acknowledge.noteHint'),
  }
}
