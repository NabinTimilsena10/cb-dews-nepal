/**
 * Before the tests: make sure both test accounts exist.
 * - The AUTHORITY test account from .env (the same one e2e_check uses).
 * - A CITIZEN test account, with a new random password each run (never stored in a file).
 */
import { randomBytes } from 'node:crypto'

import { envValue, manage, shell } from './support.ts'

export default function globalSetup() {
  envValue('E2E_STAFF_PHONE') // fails early with a clear message if .env lacks it
  shell(`
from django.conf import settings
from apps.alerts.management.commands.e2e_check import ensure_staff_account
user, created = ensure_staff_account(settings.E2E_STAFF_PHONE, settings.E2E_STAFF_PASSWORD)
print("staff account", "created" if created else "exists")
`)
  const password = `Sim-${randomBytes(12).toString('base64url')}`
  manage(['e2e_citizen'], { E2E_CITIZEN_PASSWORD: password })
  process.env.E2E_CITIZEN_PASSWORD = password
}
