/**
 * Screenshots of the citizen-report pages, desktop and phone, for the report:
 *
 *   npm run screenshots:reports     -> docs/screenshots/reports/*.png
 *
 * Makes SIMULATED reports first (simulate_report): A with photos, B next to A (a duplicate hint),
 * C outside the pilot wards, and V verified with a draft alert (shown on the public map).
 * Everything is deleted / cancelled afterwards.
 */
import { expect, test, type Browser, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'

import { cleanUp, manage, ROOT, shell, staff } from './support.ts'

const OUT = `${ROOT}docs/screenshots/reports/`
const SIZES = {
  desktop: { width: 1440, height: 900 },
  mobile: { width: 390, height: 844 },
} as const
const started = new Date().toISOString()
const created: number[] = []

function simulateReport(...args: string[]): number {
  const id = Number(manage(['simulate_report', ...args]).trim().split('\n').pop())
  created.push(id)
  return id
}

test.afterAll(() => {
  if (created.length) {
    shell(`
from apps.reports.models import HazardReport, delete_reports
delete_reports(HazardReport.objects.filter(pk__in=[${created.join(',')}], is_simulated=True, reporter__is_test_account=True))
`)
  }
  cleanUp(started)
})

/** Wait until data, photos, fonts and map tiles have loaded. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.waitForFunction(() => document.querySelectorAll('[aria-busy="true"]').length === 0)
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(500)
}

async function newPage(browser: Browser, size: keyof typeof SIZES, language: 'en' | 'ne') {
  const context = await browser.newContext({ viewport: SIZES[size], locale: 'en-GB', timezoneId: 'Asia/Kathmandu' })
  await context.addInitScript((lang) => localStorage.setItem('cbdews.language', lang), language)
  return context.newPage()
}

async function login(page: Page) {
  await page.goto('/login')
  await page.locator('#phone').fill(staff().phone)
  await page.locator('#password').fill(staff().password)
  await page.locator('form button[type="submit"]').click()
  await expect(page).toHaveURL(/\/dashboard/)
}

async function shot(page: Page, name: string, fullPage = true) {
  await settle(page)
  await page.screenshot({ path: `${OUT}${name}.png`, fullPage })
}

test('@screenshots @reports citizen report pages', async ({ browser }) => {
  test.setTimeout(300_000)
  mkdirSync(OUT, { recursive: true })
  const verified = simulateReport('--hazard', 'LANDSLIDE', '--photos', '1', '--north-m', '-250', '--minutes-ago', '90')
  const a = simulateReport('--photos', '3', '--minutes-ago', '25')
  const b = simulateReport('--photos', '0', '--north-m', '80', '--minutes-ago', '5')
  const c = simulateReport('--hazard', 'ROAD_BLOCKED', '--photos', '1', '--outside')
  // V: verified by the e2e staff account, with a draft alert made from it.
  const alertId = shell(`
from apps.accounts.models import User
from apps.reports import services
from apps.reports.models import HazardReport
officer = User.objects.get(is_test_account=True, role="AUTHORITY")
report = HazardReport.objects.get(pk=${verified})
services.start_review(report, officer)
services.verify_report(report, officer, "Screenshot: SIMULATED, checked by the test account.")
print(services.create_draft_alert(report, officer).pk)
`).trim().split('\n').pop()
  // B under review, so its page shows the Verify / Reject / Mark duplicate buttons.
  shell(`
from apps.accounts.models import User
from apps.reports import services
from apps.reports.models import HazardReport
services.start_review(HazardReport.objects.get(pk=${b}), User.objects.get(is_test_account=True, role="AUTHORITY"))
`)

  for (const size of ['desktop', 'mobile'] as const) {
    for (const language of ['en', 'ne'] as const) {
      const page = await newPage(browser, size, language)
      await login(page)
      const suffix = `${language === 'ne' ? '-ne' : ''}-${size}`
      const pages: [string, string][] = [
        ['overview', '/dashboard'],
        ['reports-list', '/dashboard/reports'],
        ['report-new', `/dashboard/reports/${a}`],
      ]
      if (language === 'en') {
        pages.push(
          ['reports-list-new-only', '/dashboard/reports?status=SUBMITTED'],
          ['report-under-review', `/dashboard/reports/${b}`],
          ['report-outside-pilot', `/dashboard/reports/${c}`],
          ['report-verified-with-alert', `/dashboard/reports/${verified}`],
          ['alert-from-report', `/dashboard/alerts/${alertId}`],
        )
      }
      for (const [name, path] of pages) {
        await page.goto(path)
        if (name.startsWith('report-')) await expect(page.getByTestId('report-location-map').locator('.leaflet-tile-loaded').first()).toBeVisible()
        if (name === 'report-new') await expect(page.getByTestId('report-photos').getByRole('img')).toHaveCount(3)
        await shot(page, `${name}${suffix}`)
      }
      if (language === 'en') {
        // Enlarged photo, the duplicate dialog (with its "note required" message) and the public map.
        await page.goto(`/dashboard/reports/${a}`)
        await page.getByTestId('report-photos').getByRole('button').first().click()
        await expect(page.getByTestId('photo-dialog').getByRole('img')).toBeVisible()
        await shot(page, `photo-enlarged-${size}`, false)
        await page.goto(`/dashboard/reports/${b}`)
        await page.getByTestId('duplicate-hint').filter({ hasText: `#${a}` }).getByRole('button').click()
        await page.getByRole('dialog').getByRole('button', { name: 'Mark duplicate' }).click() // no note yet
        await shot(page, `confirm-duplicate-dialog-${size}`, false)
        await page.goto('/map')
        await expect(page.locator('.report-marker').first()).toBeVisible()
        await shot(page, `public-map-verified-report-${size}`)
        await page.locator('.report-marker').first().click()
        await expect(page.locator('.leaflet-popup')).toContainText('Community report – verified by authority')
        await shot(page, `public-map-report-popup-${size}`, false)
      }
      await page.context().close()
    }
  }
})
