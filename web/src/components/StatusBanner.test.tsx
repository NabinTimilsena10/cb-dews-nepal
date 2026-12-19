import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatusBanner } from '@/components/StatusBanner'
import { riskByWard } from '@/lib/risk'
import { makeAlert, makeAssessment } from '@/test/fixtures'

const WARD_B = { ward: 2, ward_name_en: 'Demo Ward B', ward_name_ne: 'डेमो वडा B' }

function banner(levels: { a: string[]; b: string[] }, alerts = [] as ReturnType<typeof makeAlert>[]) {
  const results = [
    ...levels.a.map((level, i) => makeAssessment({ level: level as never, hazard: i ? 'LANDSLIDE' : 'FLOOD' })),
    ...levels.b.map((level, i) => makeAssessment({ ...WARD_B, level: level as never, hazard: i ? 'LANDSLIDE' : 'FLOOD' })),
  ]
  return render(<StatusBanner byWard={riskByWard(results)} lastUpdated="2026-12-19T08:15:00Z" alerts={alerts} />)
}

describe('StatusBanner', () => {
  it('all LOW: "All pilot wards: Low", calm, with the last data update', () => {
    const { container } = banner({ a: ['LOW', 'LOW'], b: ['LOW', 'LOW'] })
    const section = container.querySelector('section')!

    expect(section).toHaveTextContent('All pilot wards:')
    expect(section.querySelector('[data-slot="badge"][data-level="LOW"]')).toHaveTextContent('Low')
    expect(section).toHaveAttribute('data-urgent', 'false')
    expect(screen.getByText('Last data update:')).toBeInTheDocument()
    expect(screen.getByText('No active alerts from this system.')).toBeInTheDocument()
  })

  it('a HIGH ward makes it urgent and names the ward', () => {
    const { container } = banner({ a: ['HIGH', 'MODERATE'], b: ['LOW', 'LOW'] })
    const section = container.querySelector('section')!

    expect(section).toHaveAttribute('data-urgent', 'true')
    expect(section).toHaveTextContent('Highest risk:')
    expect(section).toHaveTextContent('High')
    expect(section).toHaveTextContent('in Demo Ward A')
    expect(section.querySelector('.bg-sev-high')).toBeInTheDocument()
  })

  it('an active alert makes it urgent even when all risk is LOW, and links to the alerts', () => {
    const { container } = banner({ a: ['LOW'], b: ['LOW'] }, [makeAlert({ severity: 'MODERATE' })])

    expect(container.querySelector('section')).toHaveAttribute('data-urgent', 'true')
    expect(screen.getByText('Active alerts: 1')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Read the alerts' })).toHaveAttribute('href', '#alerts-title')
  })

  it('UNKNOWN never looks safe: one LOW and one UNKNOWN ward shows Unknown, not Low', () => {
    const { container } = banner({ a: ['LOW', 'LOW'], b: ['UNKNOWN', 'LOW'] })
    const section = container.querySelector('section')!

    expect(section).toHaveAttribute('data-level', 'UNKNOWN')
    expect(section).toHaveTextContent('Highest risk:')
    expect(section).toHaveTextContent('in Demo Ward B')
    expect(screen.getByText(/does NOT mean it is safe/)).toBeInTheDocument()
    expect(section.querySelector('[data-slot="badge"][data-level="LOW"]')).not.toBeInTheDocument()
  })
})

describe('StatusBanner on a coloured (urgent) background', () => {
  it('the level badge becomes a white chip so it stays visible, still with icon and words', () => {
    const { container } = banner({ a: ['HIGH'], b: ['LOW'] })
    const badge = container.querySelector('[data-slot="badge"][data-level="HIGH"]')!

    expect(badge).toHaveClass('bg-white')
    expect(badge).not.toHaveClass('bg-sev-high')
    expect(badge.querySelector('svg[data-icon="HIGH"]')).toBeInTheDocument()
    expect(badge).toHaveTextContent('High')
  })
})
