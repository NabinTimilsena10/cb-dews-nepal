import { Component, type ErrorInfo, type ReactNode } from 'react'

import i18n from '@/i18n'

/**
 * If a page crashes, show a message instead of a blank screen (header and footer stay).
 * Opening another page (a new resetKey) tries again. React needs a class for this.
 */
export class ErrorBoundary extends Component<{ children: ReactNode; resetKey: string }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Page crashed:', error, info.componentStack)
  }

  componentDidUpdate(previous: { resetKey: string }) {
    if (this.state.failed && previous.resetKey !== this.props.resetKey) this.setState({ failed: false })
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="flex flex-col gap-3 rounded-lg border border-destructive/40 bg-red-50 p-4">
        <p className="font-semibold text-destructive">{i18n.t('common.crashed')}</p>
        <p>{i18n.t('footer.complement')}</p>
        <a href="/" className="self-start font-semibold">
          {i18n.t('alerts.back')}
        </a>
      </div>
    )
  }
}
