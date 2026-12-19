import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { WardRiskCard } from '@/components/WardRiskCard'
import { makeAssessment } from '@/test/fixtures'

const flood = (overrides = {}) => makeAssessment({ hazard: 'FLOOD', ...overrides })
const landslide = (overrides = {}) => makeAssessment({ hazard: 'LANDSLIDE', ...overrides })

describe('WardRiskCard', () => {
  it('one card per ward: the highest level is the main badge, each hazard has its own row', () => {
    const { container } = render(
      <WardRiskCard assessments={[flood({ level: 'MODERATE' }), landslide({ level: 'HIGH' })]} isDemoWard={false} />,
    )

    expect(container.querySelector('[data-slot="card"]')).toHaveAttribute('data-level', 'HIGH')
    expect(screen.getByRole('heading', { name: 'Demo Ward A' })).toBeInTheDocument()
    const floodRow = container.querySelector<HTMLElement>('[data-hazard="FLOOD"]')!
    const landslideRow = container.querySelector<HTMLElement>('[data-hazard="LANDSLIDE"]')!
    expect(within(floodRow).getByText('Flood')).toBeInTheDocument()
    expect(within(floodRow).getByText('Moderate')).toBeInTheDocument()
    expect(within(landslideRow).getByText('High')).toBeInTheDocument()
  })

  it('UNKNOWN never looks safe: LOW + UNKNOWN makes the ward UNKNOWN, grey and dashed', () => {
    const unknown = landslide({ level: 'UNKNOWN', assessed_at: null, data_source: null, metrics: {} })
    const { container } = render(<WardRiskCard assessments={[flood({ level: 'LOW' }), unknown]} isDemoWard={false} />)
    const card = container.querySelector('[data-slot="card"]')!

    expect(card).toHaveAttribute('data-level', 'UNKNOWN')
    expect(card).toHaveClass('border-l-sev-unknown', 'border-dashed')
    expect(card).not.toHaveClass('border-l-sev-low')
    expect(screen.getByText(/does NOT mean it is safe/)).toBeInTheDocument()
    // The main badge (the first one) says Unknown, not Low.
    expect(card.querySelector('[data-level="UNKNOWN"][data-slot="badge"]')).toHaveTextContent('Unknown')
  })

  it('shows the DEMO – NOT REAL badge for a demo (SIMULATED) ward', () => {
    render(<WardRiskCard assessments={[flood(), landslide()]} isDemoWard />)

    expect(screen.getByTestId('demo-badge')).toHaveTextContent('DEMO – NOT REAL')
  })

  it('shows the DEMO badge when the data is SIMULATED, even for a real ward', () => {
    render(<WardRiskCard assessments={[flood({ data_source: 'SIMULATED', metrics: { SIMULATED: { RAIN_1H: 60, RAIN_24H: 60 } } })]} isDemoWard={false} />)

    expect(screen.getByTestId('demo-badge')).toBeInTheDocument()
    expect(screen.getByText('Data: Simulated demo data')).toBeInTheDocument()
  })

  it('no demo badge for a real ward with real (MODELLED) data', () => {
    render(<WardRiskCard assessments={[flood(), landslide()]} isDemoWard={false} />)

    expect(screen.queryByTestId('demo-badge')).not.toBeInTheDocument()
  })

  it('rain values are kept whole on one line; the data source is on its own line', () => {
    const { container } = render(
      <WardRiskCard assessments={[flood({ metrics: { MODELLED: { RAIN_1H: 12.5, RAIN_24H: 40 } } })]} isDemoWard={false} />,
    )
    const line = screen.getByTestId('rain-line')

    expect(line).toHaveTextContent('Rain: 12.5 mm in 1 h · 40 mm in 24 h')
    expect(within(line).getByText('12.5 mm in 1 h')).toHaveClass('whitespace-nowrap')
    expect(within(line).getByText('40 mm in 24 h')).toHaveClass('whitespace-nowrap')
    expect(line).not.toHaveTextContent('Open-Meteo')
    expect(container).toHaveTextContent('Data: Weather model (Open-Meteo)')
  })
})
