/**
 * Wards on the staff pages. Staff also see the made-up TEST wards (Demo Ward A/B, used by
 * e2e_check and the simulate commands), always marked "TEST" so nobody mistakes one for a
 * real ward. The public pages never load them.
 */
import { useTranslation } from 'react-i18next'

import { localized, useLanguage } from '@/i18n'
import { useCurrentRisk, useWards } from '@/lib/queries'
import type { WardProperties } from '@/lib/types'

export function useStaffWards() {
  return useWards({ includeTest: true })
}

export function useStaffRisk() {
  return useCurrentRisk({ includeTest: true })
}

/** "Pokhara-9", or "Demo Ward A · TEST" for a test ward. */
export function useWardLabel() {
  const { t } = useTranslation()
  const { language } = useLanguage()
  return (ward: { properties: WardProperties }) =>
    localized(ward.properties, 'name', language) + (ward.properties.is_test ? ` · ${t('dashboard.testWard')}` : '')
}
