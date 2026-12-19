import { render } from '@testing-library/react'
import type * as React from 'react'
import { MemoryRouter } from 'react-router'

/** Render a component inside a router (for components that contain links). */
export function renderWithRouter(ui: React.ReactElement) {
  return render(<MemoryRouter>{ui}</MemoryRouter>)
}
