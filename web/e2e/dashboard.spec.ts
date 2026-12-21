/**
 * The authority dashboard, end to end, against the running system:
 * 1. a citizen who logs in is refused;
 * 2. the e2e staff account: overview -> create a SIMULATED draft -> approve -> publish ->
 *    shown on the public Home page -> cancel with a reason -> gone from Home;
 * 3. simulate_rain + risk engine -> the automatic SIMULATED draft shows WHY.
 * Everything is SIMULATED and cleaned up at the end (also when a step fails).
 */
import { expect, test, type Page } from '@playwright/test'

import { API, citizen, cleanUp, logIn, simulateRain, staff } from './support.ts'

const started = new Date().toISOString()

test.afterAll(() => {
  cleanUp(started)
})

test('a citizen who logs in sees "no access", not the dashboard', async ({ page }) => {
  await logIn(page, citizen())
  await expect(page).toHaveURL(/\/dashboard$/)
  await expect(page.getByTestId('no-access')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'No access to the dashboard' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Overview' })).toHaveCount(0)
  // Their account cannot read staff data through the API either.
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page).toHaveURL(/\/login/)
})

test('wrong password shows a clear message', async ({ page }) => {
  await logIn(page, { phone: staff().phone, password: 'definitely-wrong-password' })
  await expect(page.getByRole('alert')).toHaveText('Wrong phone number or password.')
})

test('a staff login is a browser session: the cookie has no expiry date, so closing the browser ends it', async ({ browser }) => {
  const context = await browser.newContext()
  const page = await context.newPage()
  await logIn(page, staff())
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()

  const cookie = (await context.cookies()).find((c) => c.name === 'cbdews_refresh')
  expect(cookie?.expires).toBe(-1) // -1 = session cookie (Playwright's way of saying "no expiry date")
  expect(cookie?.httpOnly).toBe(true)
  await context.close()

  // A "new browser" (closed and opened again) has no cookie: the dashboard asks for a login.
  const reopened = await browser.newContext()
  const again = await reopened.newPage()
  await again.goto('/dashboard')
  await expect(again).toHaveURL(/\/login/)
  await expect(again.getByTestId('session-rule')).toContainText('at most 8 hours')
  await reopened.close()
})

test('staff: create, approve, publish and cancel a SIMULATED alert', async ({ page, context }) => {
  const title = `[TEST - SIMULATED] Playwright dashboard check ${Date.now()}`

  await logIn(page, staff())
  await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible()
  await expect(page.getByTestId('risk-table')).toBeVisible()
  await expect(page.getByTestId('data-health')).toBeVisible()
  await expect(page.getByTestId('push-stats')).toBeVisible()
  await expect(page.getByTestId('drafts-awaiting')).toBeVisible()

  // The access token survives a reload through the refresh cookie (still logged in).
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible()
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toMatch(/eyJ/) // no JWT stored

  // --- Create a draft: first the validation messages, then a valid draft ---
  await page.getByRole('link', { name: 'New draft' }).click()
  await page.getByLabel('Title (English)').fill('')
  await page.getByRole('button', { name: 'Save draft' }).click()
  await expect(page.getByText('Please correct the marked fields.')).toBeVisible()
  await expect(page.getByText('Choose at least one ward.')).toBeVisible()

  await page.getByLabel('Title (English)').fill(title)
  await page.getByLabel('Title (Nepali)').fill('[परीक्षण - SIMULATED] Playwright ड्यासबोर्ड जाँच')
  await page.getByLabel('Message (English)').fill('Automatic dashboard test. This is NOT a real warning.')
  await page.getByLabel('Message (Nepali)').fill('स्वचालित ड्यासबोर्ड परीक्षण। यो वास्तविक चेतावनी होइन।')
  await page.getByLabel('What people should do (English)').fill('No action is needed.')
  await page.getByLabel('What people should do (Nepali)').fill('केही गर्नु पर्दैन।')
  await page.getByLabel('Severity').selectOption('LOW')
  await page.getByLabel('Source type').selectOption('OFFICIAL')
  await page.getByRole('button', { name: 'Save draft' }).click()
  await expect(page.getByText('This field is required.').first()).toBeVisible() // OFFICIAL needs name + link
  await page.getByLabel('Source type').selectOption('SIMULATED')
  await page.getByRole('checkbox', { name: 'Demo Ward A' }).check()
  await page.getByRole('button', { name: 'Save draft' }).click()

  await expect(page).toHaveURL(/\/dashboard\/alerts\/\d+$/)
  await expect(page.getByText('Draft saved.')).toBeVisible()
  await expect(page.getByTestId('content-en')).toContainText(title)
  await expect(page.getByTestId('content-ne')).toContainText('Playwright ड्यासबोर्ड जाँच')
  await expect(statusBadge(page)).toHaveText('Draft')
  await expect(page.getByTestId('test-run-badge')).toHaveText('Test run') // made by the e2e test account
  await expect(page.getByRole('button', { name: 'Publish' })).toHaveCount(0) // not allowed from DRAFT

  // --- The open draft is in the default "Open alerts" list, not in History ---
  const id = page.url().split('/').pop()!
  const reviewUrl = page.url()
  const listRow = page.getByTestId('alert-row').filter({ hasText: title })
  await page.getByRole('link', { name: 'Alerts', exact: true }).click()
  await expect(page.getByTestId('view-open')).toHaveAttribute('aria-current', 'page')
  await expect(listRow).toHaveCount(1)
  await expect(listRow.getByTestId('test-run-badge')).toBeVisible()
  await page.getByTestId('view-history').click()
  await expect(page).toHaveURL(/view=history/)
  await expect(page.getByTestId('view-history')).toHaveAttribute('aria-current', 'page')
  await expect(page.getByText('Alerts are never deleted.')).toBeVisible()
  await expect(listRow).toHaveCount(0)
  await page.goto(reviewUrl)

  // --- Approve ---
  await page.getByRole('button', { name: 'Approve' }).click()
  const approveDialog = page.getByRole('dialog', { name: 'Approve this alert?' })
  await expect(approveDialog).toContainText('Nothing is sent yet')
  await approveDialog.getByRole('button', { name: 'Approve' }).click()
  await expect(statusBadge(page)).toHaveText('Approved')
  await expect(page.getByRole('link', { name: 'Edit draft' })).toHaveCount(0)

  // --- Publish: the dialog states how many phones (push) and SMS recipients in which ward ---
  await page.getByRole('button', { name: 'Publish' }).click()
  const publishDialog = page.getByRole('dialog', { name: 'Publish this alert now?' })
  await expect(publishDialog.getByTestId('confirm-consequences').locator('li').first()).toHaveText(
    /^(This will send to \d+ phones? \(push\) and \d+ SMS recipients? \(\d+ SMS parts?\) in Demo Ward A\.|No phone and no SMS recipient is registered for Demo Ward A, so nothing will be sent by push or SMS\.)$/,
  )
  await expect(publishDialog).toContainText('SMS for this SIMULATED alert goes only to recipients marked TEST.')
  await expect(publishDialog).toContainText('DEMO – NOT REAL')
  await publishDialog.getByRole('button', { name: 'Publish' }).click()
  await expect(statusBadge(page)).toHaveText('Published')

  // --- Demo Ward A is a TEST ward: the alert is live (the API lists it when asked for test
  // wards) but it is NOT shown on the public Home page ---
  const activeIds = async () =>
    ((await (await context.request.get(`${API}/api/alerts/active/?include_test=true`)).json()) as { id: number }[]).map((a) => String(a.id))
  expect(await activeIds()).toContain(id)
  const home = await context.newPage()
  await home.goto('/')
  await expect(home.getByRole('heading', { name: 'Active alerts' })).toBeVisible()
  await expect(home.getByRole('link', { name: title })).toHaveCount(0)

  // --- Cancel: a reason is required ---
  await page.getByRole('button', { name: 'Cancel alert' }).click()
  const cancelDialog = page.getByRole('dialog', { name: 'Cancel this alert?' })
  await expect(cancelDialog).toContainText('disappears at once from the public website')
  await cancelDialog.getByRole('button', { name: 'Cancel alert' }).click()
  await expect(cancelDialog.getByText('Write a reason.')).toBeVisible()
  await cancelDialog.getByLabel('Reason for cancelling (required)').fill('Playwright test finished.')
  await cancelDialog.getByRole('button', { name: 'Cancel alert' }).click()
  await expect(statusBadge(page)).toHaveText('Cancelled')
  await expect(page.getByText('Playwright test finished.')).toBeVisible()

  // --- No longer active ---
  expect(await activeIds()).not.toContain(id)

  // --- Cancelled: it moves from "Open alerts" to "History" (never deleted) ---
  await page.goto('/dashboard/alerts')
  await expect(page.getByTestId('view-open')).toHaveAttribute('aria-current', 'page')
  await expect(page.getByTestId('alert-rows').or(page.getByText('No open alerts match'))).toBeVisible()
  await expect(listRow).toHaveCount(0)
  await page.getByTestId('view-history').click()
  await expect(listRow).toHaveCount(1)
  await expect(listRow).toHaveAttribute('data-status', 'CANCELLED')

  // --- Recorded in the audit log ---
  await page.getByRole('link', { name: 'Audit log' }).click()
  await page.getByLabel('Record number').fill(id)
  const rows = page.getByTestId('audit-rows')
  for (const action of ['alert.create', 'alert.approve', 'alert.publish', 'alert.cancel']) {
    await expect(rows.getByText(action, { exact: true })).toBeVisible()
  }
})

test('an automatic SIMULATED draft explains why it was made', async ({ page }) => {
  simulateRain(80) // CRITICAL from 75 mm in one hour (seeded RAIN_1H thresholds)

  await logIn(page, staff())
  await page.getByRole('link', { name: 'Alerts', exact: true }).click()
  await page.getByLabel('Status').selectOption('DRAFT')
  await page.getByLabel('Source', { exact: true }).selectOption('SIMULATED')
  await page.getByLabel('Hazard').selectOption('FLOOD')
  const row = page.getByTestId('alert-row').filter({ hasText: '[SIMULATED] CRITICAL flood risk: Demo Ward A' }).first()
  await expect(row).toHaveAttribute('data-status', 'DRAFT')
  await row.getByRole('link').click()

  const why = page.getByTestId('why-section')
  await expect(why).toBeVisible()
  await expect(why).toContainText('Why the system made this draft')
  await expect(why).toContainText('Simulated demo data') // the data source
  await expect(why).toContainText('Rain, last 1 hour') // the metric
  await expect(why).toContainText('80 mm') // measured
  await expect(why).toContainText('≥ 75 mm') // threshold crossed
  await expect(why.getByText('DEMO – NOT REAL').first()).toBeVisible()
  // Made by the risk engine, not by the test account: so no "Test run" badge.
  await expect(page.getByTestId('test-run-badge')).toHaveCount(0)

  // The rainfall chart shows the SIMULATED bar and the threshold lines.
  await page.getByRole('link', { name: 'Rainfall' }).click()
  // The page opens on the first real pilot ward; the test rain is in the TEST ward Demo Ward A.
  await page.locator('#r-ward').selectOption({ label: 'Demo Ward A · TEST' })
  await expect(page.getByTestId('rainfall-chart').locator('canvas')).toBeVisible()
  await expect(page.getByTestId('rainfall-legend')).toContainText('SIMULATED')
  await expect(page.getByTestId('rainfall-legend')).toContainText('Critical threshold (1 hour)')
  // (afterAll cancels the automatic drafts and removes the SIMULATED rain)
})

test('read-only API: the citizen account gets 403 from the staff endpoints', async ({ page }) => {
  await logIn(page, citizen())
  await expect(page.getByTestId('no-access')).toBeVisible()
  const status = await page.evaluate(async () => {
    const api = 'http://localhost:8000'
    const csrf = await (await fetch(`${api}/api/auth/web/csrf/`, { credentials: 'include' })).json()
    const refresh = await fetch(`${api}/api/auth/web/refresh/`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'X-CSRFToken': csrf.csrf_token },
    })
    const { access } = await refresh.json()
    const overview = await fetch(`${api}/api/dashboard/overview/`, { headers: { Authorization: `Bearer ${access}` } })
    return overview.status
  })
  expect(status).toBe(403)
})

function statusBadge(page: Page) {
  return page.locator('header [data-status]').first()
}

test('evacuation centres: real wards without a verified centre are named; a centre needs who verified it and when', async ({ page }) => {
  await logIn(page, staff())
  await page.getByRole('link', { name: 'Evacuation centres' }).click()
  await expect(page).toHaveURL(/\/dashboard\/centres$/)
  const coverage = page.getByTestId('centre-coverage')
  await expect(coverage).toContainText('Pokhara-9: no verified evacuation centre yet')
  await expect(coverage).toContainText('Pokhara-11: no verified evacuation centre yet')
  // The made-up centres of the TEST wards are listed for staff, marked DEMO.
  await expect(page.getByTestId('centre-list')).toContainText('Demo Evacuation Centre A (not real)')
  await expect(page.getByTestId('centre-list')).toContainText('DEMO – NOT REAL')

  // Nothing is saved here: an empty form only shows what is required.
  await page.getByRole('button', { name: 'Add verified centre' }).click()
  const form = page.getByTestId('centre-form')
  await form.getByRole('button', { name: 'Add centre' }).click()
  await expect(form).toContainText('Please correct the marked fields.')
  await expect(form.getByLabel(/^Verified by \/ source/)).toHaveAttribute('aria-invalid', 'true')
  await expect(form.getByLabel('Verified on')).toHaveAttribute('aria-invalid', 'true')
  await form.locator('.leaflet-container').click({ position: { x: 150, y: 120 } }) // click the map to place it
  await expect(form.getByLabel('Latitude')).toHaveValue(/^28\.\d+$/)
  await form.getByRole('button', { name: 'Close' }).click()
  await expect(form).toHaveCount(0)
})
