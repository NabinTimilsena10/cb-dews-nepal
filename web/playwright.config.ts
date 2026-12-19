/**
 * Playwright end-to-end tests against the RUNNING system (Docker backend + Vite dev server):
 *
 *   docker compose up -d          (in the project folder)
 *   npm run dev                   (in web/, another terminal)
 *   npm run e2e                   (in web/)
 *
 * They log in as the e2e test accounts, create SIMULATED alerts and clean up afterwards.
 * Phones subscribed to Demo Ward A get the test push (its title says TEST - SIMULATED).
 */
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  globalSetup: './e2e/global-setup.ts',
  fullyParallel: false,
  workers: 1, // the tests share the database: run them one after another
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [['list']],
  use: {
    baseURL: process.env.WEB_URL ?? 'http://localhost:5173',
    locale: 'en-GB',
    timezoneId: 'Asia/Kathmandu',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } }],
})
