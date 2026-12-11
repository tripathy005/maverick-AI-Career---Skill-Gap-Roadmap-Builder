import { CloudOff } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function ServiceUnavailable({ onRetry }) {
  return (
    <div className="app-error-state" role="alert">
      <CloudOff aria-hidden="true" />
      <h2>Service temporarily unavailable</h2>
      <p>
        We’re unable to load this information right now. Please try again
        shortly.
      </p>
      <div className="error-actions">
        {onRetry && (
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={onRetry}
          >
            Try again
          </button>
        )}
        <Link className="button button--primary button--small" to="/dashboard">
          Back to Dashboard
        </Link>
      </div>
    </div>
  )
}
