import { AlertTriangle, Home, RefreshCw } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function ErrorState({
  title = 'We couldn’t load this information',
  description = 'Something went wrong while loading this page. Please try again.',
  onRetry,
  action = '/dashboard',
  actionLabel = 'Back to Dashboard',
  compact = false,
}) {
  return (
    <div
      className={`app-error-state ${compact ? 'app-error-state--compact' : ''}`}
      role="alert"
    >
      <AlertTriangle aria-hidden="true" />
      <h2>{title}</h2>
      <p>{description}</p>
      <div className="error-actions">
        {onRetry && (
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={onRetry}
          >
            <RefreshCw aria-hidden="true" /> Try again
          </button>
        )}
        <Link className="button button--primary button--small" to={action}>
          <Home aria-hidden="true" /> {actionLabel}
        </Link>
      </div>
    </div>
  )
}
