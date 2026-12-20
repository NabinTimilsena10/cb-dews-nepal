/**
 * Screenshots of every dashboard page, desktop and phone, for the report:
 *
 *   npm run screenshots:dashboard     -> docs/screenshots/dashboard/*.png
 *
 * Makes an automatic SIMULATED draft first (simulate_rain + risk engine), so the pages show
 * real content, and cleans everything up afterwards.
 */
import { expect, test, type Browser, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'

import { citizen, cleanUp, DEMO_WARD_A, ROOT, shell, simulateRain, staff } from './support.ts'

const OUT = `${ROOT}docs/screenshots/dashboard/`
const SIZES = {
  desktop: { width: 1440, height: 900 },
  mobile: { width: 390, height: 844 },
} as const
const started = new Date().toISOString()

test.afterAll(() => cleanUp(started))

/** Wait until data has loaded (no skeletons), fonts are ready and the chart is drawn. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.waitForFunction(() => document.querySelectorAll('[aria-busy="true"]').length === 0)
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(300)
}

async function newPage(browser: Browser, size: keyof typeof SIZES, language: 'en' | 'ne') {
  const context = await browser.newContext({ viewport: SIZES[size], locale: 'en-GB', timezoneId: 'Asia/Kathmandu' })
  await context.addInitScript((lang) => localStorage.setItem('cbdews.language', lang), language)
  return context.newPage()
}

async function login(page: Page, account: { phone: string; password: string }) {
  await page.goto('/login')
  await page.locator('#phone').fill(account.phone)
  await page.locator('#password').fill(account.password)
  await page.locator('form button[type="submit"]').click()
  await expect(page).toHaveURL(/\/dashboard/)
}

async function shot(page: Page, name: string) {
  await settle(page)
  await page.screenshot({ path: `${OUT}${name}.png`, fullPage: true })
}

test('@screenshots dashboard pages', async ({ browser }) => {
  test.setTimeout(240_000)
  mkdirSync(OUT, { recursive: true })
  simulateRain(80)
  const draftId = shell(`
from apps.alerts.models import Alert
print(Alert.objects.filter(source_type="SIMULATED", status="DRAFT", created_by=None, hazard="FLOOD").latest("id").pk)
`).trim().split('\n').pop()
  // A SIMULATED draft made by the e2e staff account, to show the "Test run" badge (cancelled in afterAll).
  const testRunId = shell(`
from datetime import timedelta
from django.utils import timezone
from apps.accounts.models import User
from apps.alerts import services
from apps.geo.models import Ward
tester = User.objects.get(is_test_account=True, role="AUTHORITY")
alert = services.create_alert(tester, {
    "title_en": "[TEST - SIMULATED] Screenshot test run", "title_ne": "[परीक्षण - SIMULATED] स्क्रिनसट परीक्षण",
    "message_en": "Automatic screenshot test. This is NOT a real warning.",
    "message_ne": "स्वचालित स्क्रिनसट परीक्षण। यो वास्तविक चेतावनी होइन।",
    "instructions_en": "No action is needed.", "instructions_ne": "केही गर्नु पर्दैन।",
    "hazard": "FLOOD", "severity": "LOW", "source_type": "SIMULATED",
    "wards": [Ward.objects.get(pk=${DEMO_WARD_A})], "expires_at": timezone.now() + timedelta(hours=2),
})
print(alert.pk)
`).trim().split('\n').pop()

  for (const size of ['desktop', 'mobile'] as const) {
    // Login page (logged out) and a refused citizen.
    const anonymous = await newPage(browser, size, 'en')
    await anonymous.goto('/login')
    await shot(anonymous, `login-${size}`)
    await login(anonymous, citizen())
    await expect(anonymous.getByTestId('no-access')).toBeVisible()
    await shot(anonymous, `no-access-citizen-${size}`)
    await anonymous.context().close()

    for (const language of ['en', 'ne'] as const) {
      const page = await newPage(browser, size, language)
      await login(page, staff())
      const suffix = `${language === 'ne' ? '-ne' : ''}-${size}`
      const pages: [string, string][] = [
        ['overview', '/dashboard'],
        ['alert-review-auto-draft', `/dashboard/alerts/${draftId}`],
        ['centres', '/dashboard/centres'],
      ]
      if (language === 'en') {
        pages.push(
          ['alerts-list', '/dashboard/alerts'],
          ['alerts-history', '/dashboard/alerts?view=history'],
          ['alert-review-test-run', `/dashboard/alerts/${testRunId}`],
          ['alert-form-new', '/dashboard/alerts/new'],
          ['alert-form-edit', `/dashboard/alerts/${draftId}/edit`],
          ['rainfall', '/dashboard/rainfall'],
          ['audit-log', '/dashboard/audit'],
        )
      }
      for (const [name, path] of pages) {
        await page.goto(path)
        if (name === 'rainfall') await expect(page.getByTestId('rainfall-chart').locator('canvas')).toBeVisible()
        await shot(page, `${name}${suffix}`)
      }
      if (language === 'en') {
        // The form with its validation messages, and the publish confirmation dialog.
        await page.goto('/dashboard/alerts/new')
        await page.getByRole('button', { name: 'Save draft' }).click()
        await shot(page, `alert-form-errors-${size}`)
        await page.goto(`/dashboard/alerts/${draftId}`)
        await page.getByRole('button', { name: 'Cancel alert' }).click()
        await page.getByRole('dialog').getByRole('button', { name: 'Cancel alert' }).click() // no reason yet
        await settle(page)
        await page.screenshot({ path: `${OUT}confirm-cancel-dialog-${size}.png` })
      }
      await page.context().close()
    }
  }
})
