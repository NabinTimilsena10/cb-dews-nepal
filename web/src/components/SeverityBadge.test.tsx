import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { SeverityBadge } from '@/components/SeverityBadge'
import i18n from '@/i18n'
import type { Level } from '@/lib/types'

const CASES: [Level, string, string][] = [
  ['LOW', 'Low', 'bg-sev-low'],
  ['MODERATE', 'Moderate', 'bg-sev-moderate'],
  ['HIGH', 'High', 'bg-sev-high'],
  ['CRITICAL', 'Critical', 'bg-sev-critical'],
  ['UNKNOWN', 'Unknown', 'bg-sev-unknown'],
]

describe('SeverityBadge', () => {
  it.each(CASES)('shows %s as colour + icon + text', (level, label, colourClass) => {
    render(<SeverityBadge level={level} />)

    const badge = screen.getByText(label)
    expect(badge).toHaveClass(colourClass) // colour
    expect(badge.querySelector(`svg[data-icon="${level}"]`)).toBeInTheDocument() // icon
    expect(badge).toHaveTextContent(label) // words
  })

  it('each level has its own icon', () => {
    const icons = CASES.map(([level]) => {
      const { container, unmount } = render(<SeverityBadge level={level} />)
      const svg = container.querySelector('svg')!.getAttribute('class')
      unmount()
      return svg
    })
    expect(new Set(icons).size).toBe(CASES.length)
  })

  it('the icon is hidden from screen readers; the words are read instead', () => {
    render(<SeverityBadge level="HIGH" />)

    expect(screen.getByText('High').querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
  })

  it('uses Nepali words when Nepali is chosen', async () => {
    await i18n.changeLanguage('ne')
    render(<SeverityBadge level="CRITICAL" />)

    expect(screen.getByText('अति गम्भीर')).toBeInTheDocument()
  })
})
