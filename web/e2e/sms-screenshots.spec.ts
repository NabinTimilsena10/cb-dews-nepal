/**
 * Screenshots of the SMS pages, for the report and for checking the layout:
 *
 *   npm run screenshots:sms     -> docs/screenshots/sms/*.png
 *
 * Needs the two TEST recipients (python manage.py seed_sms_recipients). Makes one SIMULATED
 * alert, APPROVED but never published (so nothing is sent), to show the publish dialog with
 * its push and SMS counts. It is cancelled afterwards. No recipient is added or changed.
 */
import { expect, test, type Browser, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'

import { cleanUp, DEMO_WARD_A, ROOT, shell, staff } from './support.ts'

const OUT = `${ROOT}docs/screenshots/sms/`
const SIZES = {
  desktop: { width: 1440, height: 900 },
  mobile: { width: 390, height: 844 },
} as const
const started = new Date().toISOString()

test.afterAll(() => cleanUp(started))

async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.waitForFunction(() => document.querySelectorAll('[aria-busy="true"]').length === 0)
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(300)
}

async function newPage(browser: Browser, size: keyof typeof SIZES, language: 'en' | 'ne') {
  const context = await browser.newContext({ viewport: SIZES[size], locale: 'en-GB', timezoneId: 'Asia/Kathmandu' })
  await context.addInitScript((lang) => localStorage.setItem('cbdews.language', lang), language)
  const page = await context.newPage()
  await page.goto('/login')
  await page.locator('#phone').fill(staff().phone)
  await page.locator('#password').fill(staff().password)
  await page.locator('form button[type="submit"]').click()
  await expect(page).toHaveURL(/\/dashboard/)
  return page
}

async function shot(page: Page, name: string, fullPage = true) {
  await settle(page)
  await page.screenshot({ path: `${OUT}${name}.png`, fullPage })
}

test('@screenshots @sms SMS pages', async ({ browser }) => {
  test.setTimeout(240_000)
  mkdirSync(OUT, { recursive: true })
  // A SIMULATED alert by the e2e staff account, APPROVED but not published (cancelled in afterAll).
  const alertId = shell(`
from datetime import timedelta
from django.utils import timezone
from apps.accounts.models import User
from apps.alerts import services
from apps.geo.models import Ward
tester = User.objects.get(is_test_account=True, role="AUTHORITY")
alert = services.create_alert(tester, {
    "title_en": "[TEST - SIMULATED] SMS screenshot", "title_ne": "[परीक्षण - SIMULATED] SMS स्क्रिनसट",
    "message_en": "Automatic screenshot test. This is NOT a real warning.",
    "message_ne": "स्वचालित स्क्रिनसट परीक्षण। यो वास्तविक चेतावनी होइन।",
    "instructions_en": "No action is needed.", "instructions_ne": "केही गर्नु पर्दैन।",
    "hazard": "FLOOD", "severity": "HIGH", "source_type": "SIMULATED",
    "wards": [Ward.objects.get(pk=${DEMO_WARD_A})], "expires_at": timezone.now() + timedelta(hours=2),
})
services.approve_alert(alert, tester)
print(alert.pk)
`).trim().split('\n').pop()

  for (const language of ['en', 'ne'] as const) {
    const suffix = language === 'ne' ? '-ne' : ''
    const page = await newPage(browser, 'desktop', language)

    await page.goto('/dashboard/sms-recipients')
    await expect(page.getByTestId('sms-recipients')).toBeVisible()
    await shot(page, `sms-recipients${suffix}-desktop`)

    await page.goto('/dashboard')
    await expect(page.getByTestId('sms-stats')).toBeVisible()
    await shot(page, `overview${suffix}-desktop`)
    await page.getByTestId('sms-stats').screenshot({ path: `${OUT}overview-sms-card${suffix}.png` })

    // The alert page: who it would reach by SMS, with the SMS text opened.
    await page.goto(`/dashboard/alerts/${alertId}`)
    await page.getByTestId('sms-reach').locator('summary').click()
    await settle(page)
    await page.getByTestId('deliveries').screenshot({ path: `${OUT}alert-deliveries-sms${suffix}.png` })

    // The publish confirmation dialog. Closed again with "Go back": nothing is published.
    await page.getByRole('button', { name: language === 'en' ? 'Publish' : 'प्रकाशन गर्नुहोस्', exact: true }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await shot(page, `confirm-publish-dialog${suffix}-desktop`, false)
    await page.getByRole('dialog').getByRole('button', { name: language === 'en' ? 'Go back' : 'पछाडि जानुहोस्' }).click()

    if (language === 'en') {
      // The add form: empty with its error messages, then filled in (not saved).
      await page.goto('/dashboard/sms-recipients')
      await page.getByRole('button', { name: 'Add recipient' }).click()
      await page.getByTestId('sms-recipient-form').getByRole('button', { name: 'Add recipient' }).click()
      await shot(page, 'sms-add-form-errors-desktop')
      await page.locator('#sms-name').fill('Example Coordinator (not saved)')
      await page.locator('#sms-phone').fill('+977 9500000000')
      await page.getByTestId('sms-recipient-form').getByRole('button', { name: 'Add recipient' }).click()
      await shot(page, 'sms-add-form-bad-number-desktop')
      await page.getByRole('button', { name: 'Close' }).click()

      // Editing a seeded TEST recipient (closed without saving).
      await page.getByRole('button', { name: /^Edit TEST recipient 1/ }).click()
      await shot(page, 'sms-edit-form-desktop')
      await page.getByRole('button', { name: 'Close' }).click()
    }
    await page.context().close()
  }

  const mobile = await newPage(browser, 'mobile', 'en')
  await mobile.goto('/dashboard/sms-recipients')
  await expect(mobile.getByTestId('sms-recipients')).toBeVisible()
  await shot(mobile, 'sms-recipients-mobile')
  await mobile.context().close()
})
