/**
 * What each confirmation dialog says before a report action (Start review, Verify, Reject,
 * Mark duplicate, Create draft alert): the consequence in plain words. Pure functions
 * (t is passed in), so the wording rules are unit tested.
 */
import type { TFunction } from 'i18next'

import type { Language } from '@/i18n'

import type { Confirmation } from './confirmations'
import type { ReportAction, ReportDetail } from './types'

/** The ward name in the current language, or "Outside the pilot area". */
export function reportWardName(report: { ward_name_en: string | null; ward_name_ne: string | null }, language: Language, t: TFunction): string {
  const name = language === 'ne' ? report.ward_name_ne : report.ward_name_en
  return name ?? t('dashboard.reports.outsidePilot')
}

export function reportConfirmationFor(action: ReportAction, detail: ReportDetail, language: Language, t: TFunction): Confirmation {
  const note = {
    needsReason: true,
    reasonLabel: t('dashboard.reportConfirm.note'),
    reasonHint: t('dashboard.reportConfirm.noteHint'),
    reasonMissing: t('dashboard.confirm.noteRequired'),
  }
  switch (action) {
    case 'start_review':
      return {
        title: t('dashboard.reportConfirm.startTitle'),
        consequences: [t('dashboard.reportConfirm.startText'), t('dashboard.reportConfirm.startNext')],
        confirmLabel: t('dashboard.reportActions.start_review'),
        needsReason: false,
        danger: false,
      }
    case 'verify':
      return {
        title: t('dashboard.reportConfirm.verifyTitle'),
        consequences: [
          t('dashboard.reportConfirm.verifyPublic'),
          t('dashboard.reportConfirm.verifyNoAlert'),
          t('dashboard.reportConfirm.verifyFinal'),
        ],
        confirmLabel: t('dashboard.reportActions.verify'),
        needsReason: false,
        danger: false,
      }
    case 'withdraw':
      return {
        title: t('dashboard.reportConfirm.withdrawTitle'),
        consequences: [t('dashboard.reportConfirm.withdrawText'), t('dashboard.reportConfirm.withdrawAudit')],
        confirmLabel: t('dashboard.reportActions.withdraw'),
        danger: true,
        ...note,
      }
    case 'reject':
      return {
        title: t('dashboard.reportConfirm.rejectTitle'),
        consequences: [t('dashboard.reportConfirm.rejectText'), t('dashboard.reportConfirm.final')],
        confirmLabel: t('dashboard.reportActions.reject'),
        danger: true,
        ...note,
      }
    case 'duplicate':
      return {
        title: t('dashboard.reportConfirm.duplicateTitle'),
        consequences: [t('dashboard.reportConfirm.duplicateText'), t('dashboard.reportConfirm.final')],
        confirmLabel: t('dashboard.reportActions.duplicate'),
        danger: false,
        ...note,
      }
    case 'create_alert': {
      const source = t(detail.report.is_simulated ? 'dashboard.form.sourceTypes.SIMULATED' : 'dashboard.form.sourceTypes.COMMUNITY')
      return {
        title: t('dashboard.reportConfirm.createTitle'),
        consequences: [
          t('dashboard.reportConfirm.createDraft', { ward: reportWardName(detail.report, language, t), source }),
          t('dashboard.reportConfirm.createEdit'),
        ],
        confirmLabel: t('dashboard.reportDetail.createAlert'),
        needsReason: false,
        danger: false,
      }
    }
  }
}

/** The "duplicate of" number typed in the dialog: a positive whole number that is not this report. */
export function duplicateOfError(value: string, reportId: number): 'missing' | null {
  const id = Number(value)
  return Number.isInteger(id) && id > 0 && id !== reportId ? null : 'missing'
}
