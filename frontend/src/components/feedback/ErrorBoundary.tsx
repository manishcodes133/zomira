import { Component, type ErrorInfo, type ReactNode } from 'react'

interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
}

/** Catches rendering errors anywhere below it and shows a recoverable fallback instead of a blank page. */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false }

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Replace with structured logging / error reporting in Phase 12.
    console.error('Unhandled UI error', error, info.componentStack)
  }

  private handleReload = () => {
    window.location.reload()
  }

  render() {
    if (!this.state.hasError) return this.props.children

    return (
      <div role="alert" className="flex min-h-dvh flex-col items-center justify-center gap-4 p-6 text-center">
        <h1 className="text-2xl font-bold">Something went wrong</h1>
        <p className="max-w-md text-muted">
          We hit an unexpected problem while loading this page. Reloading usually fixes it.
        </p>
        <button
          type="button"
          onClick={this.handleReload}
          className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark"
        >
          Reload
        </button>
      </div>
    )
  }
}
