/**
 * Citizen hazard reports in the dashboard, end to end, against the running system:
 *   simulate_report makes three SIMULATED reports from the test citizen (A with 2 photos, B 80 m
 *   from A, C outside the pilot wards). The e2e staff account then:
 *   Overview card -> Reports list (new ones highlighted, map) -> report A: photos (enlarge),
 *   location, reporter, duplicate hint B -> Start review -> Verify -> shown on the public Risk map
 *   -> Create draft alert (DRAFT, SIMULATED, linked back to A)
 *   report B: Mark duplicate of A (a note is required)
 *   report C: "outside pilot area" -> Reject (a note is required)
 *   -> every step is in the audit log.
 * Clean-up (also when a step fails): the reports and their photos are deleted, the draft cancelled.
 */
import { expect, test, type Page } from '@playwright/test'

import { API, cleanUp, logIn, manage, shell, staff } from './support.ts'

const started = new Date().toISOString()
const created: number[] = []

/** simulate_report prints the new report's id on its last line. */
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
print("deleted reports", [${created.join(',')}])
`)
  }
  cleanUp(started) // cancels the SIMULATED draft alert made from report A
})

function reportStatus(page: Page) {
  return page.locator('main header [data-report-status]').first()
}

async function confirmIn(page: Page, title: string, button: string) {
  const dialog = page.getByRole('dialog', { name: title })
  await dialog.getByRole('button', { name: button }).click()
  return dialog
}

test('staff review citizen reports: verify, duplicate, reject, draft alert', async ({ page, context }) => {
  test.setTimeout(150_000)
  const a = simulateReport('--photos', '2', '--minutes-ago', '20')
  const b = simulateReport('--photos', '0', '--north-m', '80', '--minutes-ago', '5')
  const c = simulateReport('--photos', '1', '--outside')

  // --- Overview: the "new reports" card leads to the new reports ---
  await logIn(page, staff())
  const card = page.getByTestId('reports-awaiting')
  await expect(card).toContainText(/\d+ new reports? awaiting review/)
  await card.click()
  await expect(page).toHaveURL(/\/dashboard\/reports\?status=SUBMITTED$/)
  await expect(page.getByLabel('Status')).toHaveValue('SUBMITTED')
  const rowA = page.getByTestId('report-row').filter({ has: page.getByText(`#${a}`, { exact: true }) })
  await expect(rowA).toHaveAttribute('data-status', 'SUBMITTED')
  await expect(rowA).toContainText('Needs review')
  await expect(rowA).toContainText('DEMO – NOT REAL')
  await expect(rowA).toContainText('2 photos')
  await expect(page.getByTestId('reports-map').locator('.leaflet-container')).toBeVisible()
  const rowC = page.getByTestId('report-row').filter({ has: page.getByText(`#${c}`, { exact: true }) })
  await expect(rowC).toContainText('Outside the pilot area')

  // --- Report A: everything staff need to decide ---
  await rowA.getByRole('link').click()
  await expect(page).toHaveURL(new RegExp(`/dashboard/reports/${a}$`))
  await expect(reportStatus(page)).toHaveText('New')
  await expect(page.getByTestId('report-description')).toContainText('[SIMULATED] Water is coming over the footpath')
  const thumbs = page.getByTestId('report-photos').getByRole('img')
  await expect(thumbs).toHaveCount(2)
  await expect(thumbs.first()).toHaveAttribute('src', /^data:image\/jpeg;base64,/) // downloaded with the login token
  await page.getByRole('button', { name: 'Show photo 1 larger' }).click()
  const photoDialog = page.getByTestId('photo-dialog')
  await expect(photoDialog.getByRole('img', { name: `Photo 1 of report #${a}` })).toBeVisible()
  await photoDialog.getByRole('button', { name: 'Close' }).click()
  await expect(photoDialog).toHaveCount(0)
  await expect(page.getByTestId('report-ward')).toHaveText('Demo Ward A')
  await expect(page.getByTestId('report-location-map').locator('.leaflet-container')).toBeVisible()
  await expect(page.getByText('GPS accuracy: about 15 m')).toBeVisible()
  await expect(page.getByTestId('reporter')).toContainText('E2E Test Citizen (SIMULATED)')
  await expect(page.getByTestId('reporter')).toContainText('9800000098')
  const hint = page.getByTestId('duplicate-hint').filter({ hasText: `#${b}` })
  await expect(hint).toContainText(/\d+ m away/)
  await expect(page.getByRole('button', { name: 'Verify' })).toHaveCount(0) // review must start first

  // --- Start review, then verify ---
  await page.getByRole('button', { name: 'Start review' }).click()
  await confirmIn(page, 'Start reviewing this report?', 'Start review')
  await expect(reportStatus(page)).toHaveText('Under review')
  await page.getByRole('button', { name: 'Verify' }).click()
  const verify = page.getByRole('dialog', { name: 'Verify this report?' })
  await expect(verify).toContainText('without the name, phone, text or photos')
  await verify.getByRole('button', { name: 'Verify' }).click()
  await expect(reportStatus(page)).toHaveText('Verified')
  await expect(page.getByTestId('action-done')).toContainText('shown on the public risk map')

  // --- Public: the report is in Demo Ward A, a TEST ward, so the public map leaves it out;
  // asked for test wards, the API lists it, without private data ---
  const verified = (await (await context.request.get(`${API}/api/reports/verified/?include_test=true`)).json()) as {
    features: { id: number; properties: Record<string, unknown> }[]
  }
  const listed = verified.features.find((f) => f.id === a)
  expect(listed?.properties.is_simulated).toBe(true)
  expect(Object.keys(listed?.properties ?? {}).sort()).toEqual(['hazard_type', 'is_simulated', 'observed_at', 'verified_at', 'ward'])
  const map = await context.newPage()
  await map.goto('/map')
  const verifiedList = map.getByTestId('verified-reports')
  await expect(verifiedList).toContainText('Verified community reports (last 48 hours)')
  await expect(verifiedList).not.toContainText('DEMO – NOT REAL')
  await expect(map.getByText('Community report – verified by authority').first()).toBeVisible() // legend
  await expect(map.locator('body')).not.toContainText('9800000098')
  await expect(map.locator('body')).not.toContainText('Water is coming over the footpath')
  await map.close()

  // --- Create a draft alert from the verified report ---
  await page.getByRole('button', { name: 'Create draft alert' }).click()
  const create = page.getByRole('dialog', { name: 'Create a draft alert from this report?' })
  await expect(create).toContainText('A DRAFT alert is made for Demo Ward A, with the source "Simulated (demo, not real)". Nothing is sent.')
  await create.getByRole('button', { name: 'Create draft alert' }).click()
  await expect(page).toHaveURL(/\/dashboard\/alerts\/\d+$/)
  await expect(page.locator('header [data-status]').first()).toHaveText('Draft')
  await expect(page.getByTestId('demo-badge').first()).toBeVisible() // SIMULATED source, shown as demo
  await expect(page.getByTestId('content-en')).toContainText('verified by the authority')
  await expect(page.getByTestId('content-ne')).toContainText('पुष्टि')
  await page.getByTestId('source-reports').getByRole('link', { name: `#${a}` }).click()
  await expect(page.getByTestId('report-alert-link')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Create draft alert' })).toHaveCount(0) // only once

  // --- Report B: a duplicate of A (a note is required) ---
  await page.goto(`/dashboard/reports/${b}`)
  await page.getByRole('button', { name: 'Start review' }).click()
  await confirmIn(page, 'Start reviewing this report?', 'Start review')
  await expect(reportStatus(page)).toHaveText('Under review')
  await page.getByTestId('duplicate-hint').filter({ hasText: `#${a}` }).getByRole('button', { name: `Mark as duplicate of #${a}` }).click()
  const duplicate = page.getByRole('dialog', { name: 'Mark this report as a duplicate?' })
  await expect(duplicate.getByLabel('Number of the original report')).toHaveValue(String(a))
  await duplicate.getByRole('button', { name: 'Mark duplicate' }).click()
  await expect(duplicate.getByText('Write a note.')).toBeVisible()
  await duplicate.getByLabel('Note (required, staff only)').fill('Playwright: same flood as the other report.')
  await duplicate.getByRole('button', { name: 'Mark duplicate' }).click()
  await expect(reportStatus(page)).toHaveText('Duplicate')
  await expect(page.getByTestId('review-details')).toContainText('Playwright: same flood as the other report.')
  await expect(page.getByTestId('review-details').getByRole('link', { name: `#${a}` })).toBeVisible()

  // --- Report C: outside the pilot area, rejected (a note is required) ---
  await page.goto(`/dashboard/reports/${c}`)
  await expect(page.getByTestId('outside-pilot')).toBeVisible()
  await expect(page.getByTestId('report-ward')).toHaveText('Outside the pilot area')
  await page.getByRole('button', { name: 'Start review' }).click()
  await confirmIn(page, 'Start reviewing this report?', 'Start review')
  await page.getByRole('button', { name: 'Reject' }).click()
  const reject = page.getByRole('dialog', { name: 'Reject this report?' })
  await reject.getByRole('button', { name: 'Reject' }).click()
  await expect(reject.getByText('Write a note.')).toBeVisible()
  await reject.getByLabel('Note (required, staff only)').fill('Playwright: outside the pilot area, test only.')
  await reject.getByRole('button', { name: 'Reject' }).click()
  await expect(reportStatus(page)).toHaveText('Rejected')
  await expect(page.getByText('No actions are possible for this report now.')).toBeVisible()

  // --- Every step is in the audit log ---
  await page.getByRole('link', { name: 'Audit log' }).click()
  await page.getByLabel('Record number').fill(String(a))
  const rows = page.getByTestId('audit-rows')
  for (const action of ['report.submit', 'report.start_review', 'report.verify', 'report.create_alert']) {
    await expect(rows.getByText(action, { exact: true })).toBeVisible()
  }
})
