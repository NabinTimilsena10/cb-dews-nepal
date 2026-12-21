import { fireEvent, render, screen } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'

import { ConfirmDialog } from './ConfirmDialog'
import type { Confirmation } from './confirmations'

beforeAll(() => {
  // jsdom has no <dialog> methods yet.
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
})

const base: Confirmation = {
  title: 'Sure?',
  consequences: ['It happens.'],
  confirmLabel: 'Do it',
  needsReason: true,
  danger: false,
  reasonLabel: 'Note',
}

describe('ConfirmDialog text field', () => {
  it('a required reason: empty is refused', () => {
    const onConfirm = vi.fn()
    render(<ConfirmDialog confirmation={base} busy={false} onConfirm={onConfirm} onClose={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: 'Do it' }))
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('an optional note: empty is fine, and a note is sent trimmed', () => {
    const onConfirm = vi.fn()
    const { unmount } = render(
      <ConfirmDialog confirmation={{ ...base, reasonOptional: true }} busy={false} onConfirm={onConfirm} onClose={() => {}} />,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Do it' }))
    expect(onConfirm).toHaveBeenCalledWith('')
    unmount()

    render(<ConfirmDialog confirmation={{ ...base, reasonOptional: true }} busy={false} onConfirm={onConfirm} onClose={() => {}} />)
    expect(screen.getByLabelText(/Note/)).not.toBeRequired()
    fireEvent.change(screen.getByLabelText(/Note/), { target: { value: '  laptop offline  ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Do it' }))
    expect(onConfirm).toHaveBeenLastCalledWith('laptop offline')
  })
})
