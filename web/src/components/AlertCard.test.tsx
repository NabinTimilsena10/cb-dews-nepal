import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { AlertCard } from '@/components/AlertCard'
import { makeAlert } from '@/test/fixtures'
import { renderWithRouter } from '@/test/render'

describe('AlertCard', () => {
  it('a SIMULATED alert shows a clear DEMO – NOT REAL banner', () => {
    renderWithRouter(<AlertCard alert={makeAlert({ source_type: 'SIMULATED' })} wardNames={['Demo Ward A']} />)

    const banner = screen.getByTestId('demo-badge')
    expect(banner).toHaveTextContent('DEMO – NOT REAL')
    expect(banner).toHaveTextContent('It is NOT a real warning')
  })

  it('an OFFICIAL alert shows its source and no demo banner', () => {
    renderWithRouter(
      <AlertCard alert={makeAlert({ source_type: 'OFFICIAL', source_name: 'DHM' })} wardNames={['Demo Ward A']} />,
    )

    expect(screen.queryByTestId('demo-badge')).not.toBeInTheDocument()
    expect(screen.getByText('Source: Official (DHM)')).toBeInTheDocument()
  })

  it('shows severity, wards and links to the detail page', () => {
    renderWithRouter(<AlertCard alert={makeAlert({ id: 42, severity: 'CRITICAL' })} wardNames={['Demo Ward A']} />)

    expect(screen.getByText('Critical')).toBeInTheDocument()
    expect(screen.getByText('Demo Ward A')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Read the full alert' })).toHaveAttribute('href', '/alerts/42')
  })
})
