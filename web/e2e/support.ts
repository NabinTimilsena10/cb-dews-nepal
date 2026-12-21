/**
 * Helpers for the Playwright tests: the test accounts, and commands run in the backend
 * container (simulate_rain, the risk engine, clean-up). Everything created is SIMULATED.
 */
import { expect, type Page } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

export const ROOT = fileURLToPath(new URL('../../', import.meta.url))
export const DEMO_WARD_A = 1
/** The API, for checks that the browser pages cannot show (e.g. hidden TEST-ward data). */
export const API = process.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
export const CITIZEN_PHONE = '9800000098'

/** A value from the root .env (where E2E_STAFF_PHONE and E2E_STAFF_PASSWORD are). Never printed. */
export function envValue(name: string): string {
  if (process.env[name]) return process.env[name]!
  const line = readFileSync(`${ROOT}.env`, 'utf8')
    .split(/\r?\n/)
    .find((l) => l.startsWith(`${name}=`))
  const value = line?.slice(name.length + 1).trim()
  if (!value) throw new Error(`${name} is missing from .env`)
  return value
}

export const staff = () => ({ phone: envValue('E2E_STAFF_PHONE'), password: envValue('E2E_STAFF_PASSWORD') })
export const citizen = () => ({ phone: CITIZEN_PHONE, password: process.env.E2E_CITIZEN_PASSWORD! })

/** Run a manage.py command in the backend container and return its output. */
export function manage(args: string[], env: Record<string, string> = {}): string {
  const envArgs = Object.entries(env).flatMap(([k, v]) => ['-e', `${k}=${v}`])
  return execFileSync('docker', ['compose', 'exec', '-T', ...envArgs, 'backend', 'python', 'manage.py', ...args], {
    cwd: ROOT,
    encoding: 'utf8',
  })
}

/** Run Python in the Django shell (for clean-up). */
export function shell(code: string): string {
  return manage(['shell', '-c', code])
}

/**
 * Log in through the login page. Login is limited to 5 tries a minute per phone number (a
 * security rule, not changed for tests). The whole suite logs in more often than that, so if
 * the page says "please wait N seconds", wait that long and try again, like a person would.
 */
export async function logIn(page: Page, account: { phone: string; password: string }, path = '/dashboard') {
  await page.goto(path)
  await expect(page).toHaveURL(/\/login/)
  for (let attempt = 0; attempt < 4; attempt++) {
    await page.getByLabel(/Phone number/).fill(account.phone)
    await page.getByLabel('Password').fill(account.password)
    await page.getByRole('button', { name: 'Log in' }).click()
    const wait = page.getByRole('alert').filter({ hasText: /Too many login attempts/ })
    const limited = await Promise.race([
      page.waitForURL((url) => !url.pathname.startsWith('/login')).then(() => false, () => false),
      wait.waitFor().then(() => true, () => false),
      // A wrong password stays on /login with another message: the caller checks that.
      page.getByRole('alert').filter({ hasNotText: /Too many login attempts/ }).waitFor().then(() => false, () => false),
    ])
    if (!limited) return
    const seconds = Number((await wait.textContent())?.match(/(\d+) seconds?/)?.[1] ?? 60)
    await page.waitForTimeout((seconds + 1) * 1000)
    await page.getByRole('button', { name: 'Log in' }).waitFor({ state: 'visible' })
    await expect(page.getByRole('button', { name: 'Log in' })).toBeEnabled({ timeout: 70_000 })
  }
  throw new Error('Could not log in: still rate limited after 4 tries')
}

/** SIMULATED rain in Demo Ward A, then the risk engine (makes automatic SIMULATED drafts). */
export function simulateRain(mm = 80) {
  manage(['simulate_rain', '--ward', String(DEMO_WARD_A), '--mm-per-hour', String(mm), '--hours', '1'])
  manage(['assess_risk'])
}

/**
 * Clean-up: remove the SIMULATED rain of Demo Ward A and re-run the risk engine, then cancel
 * every still-open alert created since `since` (ISO) that is SIMULATED. Alerts that existed
 * before the test are never touched.
 */
export function cleanUp(since: string) {
  // The SIMULATED rain goes first. Otherwise the scheduled risk-engine run (every 15 min) can see
  // the rain just after a draft was cancelled and make a new one that nobody cancels.
  manage(['simulate_rain', '--clear', '--ward', String(DEMO_WARD_A)])
  manage(['assess_risk'])
  shell(`
from apps.alerts import services
from apps.alerts.models import Alert
from django.utils.dateparse import parse_datetime
left = Alert.objects.filter(created_at__gte=parse_datetime("${since}"), source_type="SIMULATED", status__in=["DRAFT", "APPROVED", "PUBLISHED"])
print("cancelled", [services.cancel_alert(a, None, "Playwright e2e finished: automatic clean-up of SIMULATED test data.").pk for a in left])
`)
}
