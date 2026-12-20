import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import type * as React from 'react'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import i18n from '@/i18n'
import { getJson } from '@/lib/api'
import { ContactsPage } from '@/pages/ContactsPage'
import { SafetyPage } from '@/pages/SafetyPage'
import { makeContact, makeGuideline } from '@/test/fixtures'


vi.mock('@/lib/api', async (original) => ({ ...(await original<object>()), getJson: vi.fn() }))

const answers: Record<string, unknown> = {}

function show(ui: React.ReactElement, path = '/') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  for (const key of Object.keys(answers)) delete answers[key]
  answers['/api/wards/'] = { type: 'FeatureCollection', features: [] }
  vi.mocked(getJson).mockImplementation(async (path: string) => {
    if (!(path in answers)) throw new Error(`unexpected request ${path}`)
    return answers[path]
  })
})

describe('ContactsPage', () => {
  it('lists numbers as tap-to-call links with the verified date and source', async () => {
    answers['/api/contacts/'] = [
      makeContact(),
      makeContact({ id: 2, name_en: 'Disaster hotline', category: 'DISASTER', phone: '1234', display_order: 40 }),
    ]

    show(<ContactsPage />)

    const call = await screen.findByRole('link', { name: 'Call Nepal Police on 100' })
    expect(call).toHaveAttribute('href', 'tel:100')
    expect(screen.getByRole('link', { name: 'Call Disaster hotline on 1234' })).toHaveAttribute('href', 'tel:1234')
    const card = screen.getAllByTestId('contact-card')[0]
    expect(card).toHaveTextContent('Verified on 20 Dec 2026')
    expect(within(card).getByRole('link', { name: 'Ncell emergency services page' })).toHaveAttribute(
      'href',
      'https://www.ncell.com.np/en/individual/emergency-services-information',
    )
  })

  it('shows Nepali names and Devanagari digits but dials the same number', async () => {
    answers['/api/contacts/'] = [makeContact()]
    await i18n.changeLanguage('ne')

    show(<ContactsPage />)

    const call = await screen.findByRole('link', { name: /नेपाल प्रहरी/ })
    expect(call).toHaveTextContent('१०० मा फोन गर्नुहोस्')
    expect(call).toHaveAttribute('href', 'tel:100')
    expect(screen.getByText(/२० डिसेम्बर २०२६ मा जाँच गरिएको/)).toBeInTheDocument()
  })

  it('says so when the numbers cannot be loaded', async () => {
    vi.mocked(getJson).mockRejectedValue(new Error('down'))
    show(<ContactsPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('The emergency numbers could not be loaded.')
  })
})

describe('SafetyPage', () => {
  beforeEach(() => {
    answers['/api/guidelines/'] = [
      makeGuideline({ id: 1, phase: 'DURING', title_en: 'Move to higher ground' }),
      makeGuideline({ id: 2, phase: 'BEFORE', title_en: 'Know your way out' }),
      makeGuideline({ id: 3, hazard: 'LANDSLIDE', phase: 'AFTER', title_en: 'Keep away from the slide area' }),
    ]
  })

  it('shows the first hazard by phase, in order, with the prototype note and source', async () => {
    show(<SafetyPage />, '/safety')

    expect(await screen.findByRole('button', { name: 'Flood' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Before', 'During'])
    expect(screen.getAllByTestId('guideline').map((g) => g.querySelector('h3')?.textContent)).toEqual([
      'Know your way out',
      'Move to higher ground',
    ])
    expect(screen.getByRole('note')).toHaveTextContent('still to be reviewed against official NDRRMA and Nepal Red Cross material')
    expect(screen.getByText(/Source:/)).toHaveTextContent('CB-DEWS prototype content')
    expect(screen.queryByText('Keep away from the slide area')).not.toBeInTheDocument()
  })

  it('switches hazard with the buttons and opens the hazard named in the address', async () => {
    show(<SafetyPage />, '/safety?hazard=LANDSLIDE')

    expect(await screen.findByText('Keep away from the slide area')).toBeInTheDocument()
    screen.getByRole('button', { name: 'Flood' }).click()
    expect(await screen.findByText('Know your way out')).toBeInTheDocument()
    expect(screen.queryByText('Keep away from the slide area')).not.toBeInTheDocument()
  })

  it('shows no prototype note once the guidance has been reviewed', async () => {
    answers['/api/guidelines/'] = [makeGuideline({ is_prototype: false, source_name: 'NDRRMA', source_url: 'https://example.org/' })]
    show(<SafetyPage />, '/safety')
    expect(await screen.findByText('Know your way out')).toBeInTheDocument()
    expect(screen.queryByRole('note')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'NDRRMA' })).toHaveAttribute('href', 'https://example.org/')
  })
})
