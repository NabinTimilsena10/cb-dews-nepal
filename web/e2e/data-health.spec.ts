/**
 * The Data health card: acknowledging a failed download ("someone has looked at this").
 *
 *   npm run e2e                  -> the functional test below
 *   npm run screenshots:health   -> docs/screenshots/data-health/*.png
 *
 * Both tests make their own SIMULATED failed downloads (source SIMULATED, error text says
 * "[SIMULATED] ... not real") and delete exactly those afterwards. Real failures are never
 * acknowledged or changed. The audit entries stay, like every audit entry.
 */
import { expect, test, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'

import { logIn, ROOT, shell, staff } from './support.ts'

const OUT = `${ROOT}docs/screenshots/data-health/`
const created: number[] = []

/** A SIMULATED failed (or partial) download, started [minutesAgo] ago. Returns its id. */
function simulatedFailure(status: 'FAILED' | 'PARTIAL', minutesAgo: number): number {
  const out = shell(`
from datetime import timedelta
from django.utils import timezone
from apps.monitoring.models import IngestionRun
run = IngestionRun.objects.create(source="SIMULATED", status="${status}", finished_at=timezone.now(),
    error="[SIMULATED] Demo point: network error: Name or service not known (test, not real)")
IngestionRun.objects.filter(pk=run.pk).update(started_at=timezone.now() - timedelta(minutes=${minutesAgo}))
print(run.pk)
`)
  const id = Number(out.trim().split('\n').pop())
  created.push(id)
  return id
}

test.afterAll(() => {
  if (created.length === 0) return
  // Only the SIMULATED runs these tests made.
  shell(`
from apps.monitoring.models import IngestionRun
print("deleted", IngestionRun.objects.filter(pk__in=[${created.join(',')}], source="SIMULATED").delete())
`)
})

test('data health: acknowledge a SIMULATED failed download with a note', async ({ page }) => {
  test.setTimeout(240_000) // logIn may wait for the login rate limit
  const id = simulatedFailure('FAILED', 1)
  await logIn(page, staff())
  const card = page.getByTestId('data-health')
  const failure = card.getByTestId(`failure-${id}`)
  await expect(failure).toBeVisible()
  await expect(failure.getByTestId('demo-badge')).toBeVisible() // SIMULATED is never shown as real
  const openBefore = Number(await card.getByTestId('open-failures').textContent())

  await failure.getByRole('button', { name: 'Acknowledge' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('Nothing is deleted')
  await dialog.getByLabel(/Note \(optional\)/).fill('[SIMULATED] Playwright test: checked, not real')
  await dialog.getByRole('button', { name: 'Acknowledge' }).click()

  await expect(dialog).toBeHidden()
  await expect(card.getByTestId(`failure-${id}`)).toHaveCount(0)
  await expect(card.getByTestId('open-failures')).toHaveText(String(openBefore - 1))
  const reviewed = card.getByTestId('reviewed-problems')
  await expect(reviewed).not.toHaveAttribute('open') // collapsed
  await reviewed.locator('summary').click()
  const entry = reviewed.getByTestId(`reviewed-${id}`)
  await expect(entry).toContainText(/Reviewed by .+, \d+ \w+ \d{4}/)
  await expect(entry).toContainText('[SIMULATED] Playwright test: checked, not real')

  const audit = shell(`
from apps.audit.models import AuditLog
e = AuditLog.objects.filter(action="ingestion.acknowledge", target_id="${id}").get()
print(e.actor.phone == "${staff().phone}", e.details["note"])
`)
  expect(audit).toContain('True [SIMULATED] Playwright test: checked, not real')
})

// --- Screenshots ---

const SIZES = { desktop: { width: 1440, height: 900 }, mobile: { width: 390, height: 844 } } as const


async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(300)
}

test('@screenshots @health Data health card with open and reviewed problems', async ({ browser }) => {
  test.setTimeout(180_000)
  mkdirSync(OUT, { recursive: true })
  const open = simulatedFailure('FAILED', 2)
  const done = simulatedFailure('PARTIAL', 5)
  shell(`
from django.conf import settings
from apps.accounts.models import User
from apps.monitoring.models import IngestionRun
from apps.monitoring.services import acknowledge_run
acknowledge_run(IngestionRun.objects.get(pk=${done}, source="SIMULATED"), User.objects.get(phone=settings.E2E_STAFF_PHONE),
    "[SIMULATED] Example note: the laptop had no internet for a few minutes.")
`)

  // One login for all eight pictures (login is rate limited); language and size change in place.
  const context = await browser.newContext({ viewport: SIZES.desktop, locale: 'en-GB', timezoneId: 'Asia/Kathmandu' })
  const page = await context.newPage()
  await logIn(page, staff())
  for (const language of ['en', 'ne'] as const) {
    for (const size of ['desktop', 'mobile'] as const) {
      await page.evaluate((lang) => localStorage.setItem('cbdews.language', lang), language)
      await page.setViewportSize(SIZES[size])
      await page.reload()
      const card = page.getByTestId('data-health')
      await expect(card.getByTestId(`failure-${open}`)).toBeVisible()
      await card.getByTestId('reviewed-problems').locator('summary').click()
      await expect(card.getByTestId(`reviewed-${done}`)).toBeVisible()
      await settle(page)
      await card.screenshot({ path: `${OUT}data-health-${language}-${size}.png` })

      if (size === 'desktop') {
        await card.getByTestId(`failure-${open}`).getByRole('button').click()
        await expect(page.getByRole('dialog')).toBeVisible()
        await settle(page)
        await page.screenshot({ path: `${OUT}acknowledge-dialog-${language}.png` })
        await page.getByRole('dialog').getByRole('button').first().click() // Go back
      }
    }
  }
  await context.close()
})
