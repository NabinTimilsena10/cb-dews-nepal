import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import i18n from '@/i18n'
import { getJson } from '@/lib/api'
import { HomePage } from '@/pages/HomePage'

vi.mock('@/lib/api', async (original) => ({ ...(await original<object>()), getJson: vi.fn() }))

const answers: Record<string, unknown> = {
  '/api/risk/current/': { last_updated: null, note: '', results: [] },
  '/api/alerts/active/': [],
  '/api/wards/': { type: 'FeatureCollection', features: [] },
}

function show() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.mocked(getJson).mockImplementation(async (path: string) => {
    if (!(path in answers)) throw new Error(`unexpected request ${path}`)
    return answers[path]
  })
})

// The same rainfall estimate as the phone app's card, with the same title.
describe('HomePage risk section', () => {
  it('says the risk comes from rainfall and is not an official warning', async () => {
    show()
    expect(await screen.findByRole('heading', { name: 'Risk from rainfall now' })).toBeInTheDocument()
    expect(screen.getByText(/Automatic assessment from rainfall thresholds/)).toHaveTextContent('It is not an official warning.')
  })

  it('has the Nepali title', async () => {
    await i18n.changeLanguage('ne')
    show()
    expect(await screen.findByRole('heading', { name: 'वर्षाका आधारमा अहिलेको जोखिम' })).toBeInTheDocument()
  })
})
