import { Component } from 'react'
import { BRANDING } from '../../config/branding.js'

function BoundaryFallback({ onRetry }) {
  function goHome() {
    window.location.assign('/')
  }
  return (
    <main className="global-error-page">
      <div className="global-error-card">
        <div className="error-illustration" aria-hidden="true">
          !
        </div>
        <p className="eyebrow">{BRANDING.name}</p>
        <h1>Something went wrong</h1>
        <p>We encountered an unexpected problem. Please try again.</p>
        <div className="error-actions">
          <button
            type="button"
            className="button button--primary"
            onClick={onRetry}
          >
            Try Again
          </button>
          <button
            type="button"
            className="button button--secondary"
            onClick={goHome}
          >
            Return to Home
          </button>
        </div>
      </div>
    </main>
  )
}

export default class ErrorBoundary extends Component {
  state = { hasError: false }
  static getDerivedStateFromError() {
    return { hasError: true }
  }
  handleRetry = () => {
    this.setState({ hasError: false })
  }
  render() {
    return this.state.hasError ? (
      <BoundaryFallback onRetry={this.handleRetry} />
    ) : (
      this.props.children
    )
  }
}
