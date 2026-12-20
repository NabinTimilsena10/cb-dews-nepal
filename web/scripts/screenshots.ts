/**
 * Screenshots of the public pages for the report, at desktop and phone width.
 *
 *   npm run dev                       (in another terminal; backend running too)
 *   npm run screenshots               -> docs/screenshots/web/*.png
 *   npm run screenshots -- 12         (use alert #12 for the detail page)
 *   npm run screenshots -- --only=safety,contacts
 *   npm run screenshots -- --only=home --state=high
 *                                     (only the home page, saved as home-high-*.png)
 *
 * Without an alert id, the first active alert from the API is used.
 * Needs the Chromium browser once: npx playwright install chromium
 */
import { chromium, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const WEB = process.env.WEB_URL ?? 'http://localhost:5173'
const API = process.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
const OUT = fileURLToPath(new URL('../../docs/screenshots/web/', import.meta.url))

const SIZES = {
  desktop: { width: 1440, height: 900 },
  mobile: { width: 390, height: 844 },
}

async function firstActiveAlertId(): Promise<string | undefined> {
  const response = await fetch(`${API}/api/alerts/active/`)
  const alerts = (await response.json()) as { id: number }[]
  return alerts[0]?.id.toString()
}

/** Wait until data has loaded (no skeletons left) and, on the map, the tiles are drawn. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.waitForFunction(() => document.querySelectorAll('[aria-busy="true"]').length === 0)
  if (await page.locator('.leaflet-container').count()) {
    await page.waitForFunction(() => {
      const tiles = [...document.querySelectorAll<HTMLImageElement>('.leaflet-tile')]
      return tiles.length > 0 && tiles.every((tile) => tile.complete)
    })
  }
  await page.evaluate(() => document.fonts.ready)
}

/** --name=value options; any other argument is the alert id. */
function options() {
  const named = new Map<string, string>()
  let alertId: string | undefined
  for (const arg of process.argv.slice(2)) {
    const match = /^--(\w+)=(.*)$/.exec(arg)
    if (match) named.set(match[1], match[2])
    else alertId = arg
  }
  return { alertId, only: named.get('only')?.split(','), state: named.get('state') }
}

async function main() {
  const { alertId: givenId, only, state } = options()
  let pages: [string, string][] = [
    ['home', '/'],
    ['map', '/map'],
    ['safety', '/safety'],
    ['safety-landslide', '/safety?hazard=LANDSLIDE'],
    ['contacts', '/contacts'],
  ]
  if (!only || only.includes('alert-detail')) {
    const alertId = givenId ?? (await firstActiveAlertId())
    if (alertId) pages.push(['alert-detail', `/alerts/${alertId}`])
    else console.warn('No active alert: skipping the alert detail page.')
  }
  if (only) pages = pages.filter(([name]) => only.includes(name))
  const suffix = state ? `-${state}` : ''

  mkdirSync(OUT, { recursive: true })
  const browser = await chromium.launch()
  try {
    for (const [sizeName, viewport] of Object.entries(SIZES)) {
      for (const language of ['en', 'ne']) {
        const context = await browser.newContext({ viewport, locale: language === 'ne' ? 'ne-NP' : 'en-GB' })
        await context.addInitScript((lang) => localStorage.setItem('cbdews.language', lang), language)
        const page = await context.newPage()
        for (const [name, path] of pages) {
          // Nepali: the home page and the safety pages (their texts are the point of those pages).
          if (language === 'ne' && !['home', 'safety', 'contacts'].includes(name)) continue
          await page.goto(WEB + path)
          await settle(page)
          const file = `${OUT}${name}${suffix}${language === 'ne' ? '-ne' : ''}-${sizeName}.png`
          await page.screenshot({ path: file, fullPage: true })
          console.log('saved', file)
        }
        await context.close()
      }
    }
  } finally {
    await browser.close()
  }
}

await main()
