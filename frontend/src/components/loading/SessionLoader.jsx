import { Link } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth.js'
import AuthLayout from '../auth/AuthLayout.jsx'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'
import { getSessionRestoreErrorMessage } from '../../utils/apiErrors.js'

export default function SessionLoader() {
  const { status, error, restoreSession } = useAuth()
  if (status === 'unavailable') {
    return (
      <AuthLayout title="Could not restore your session">
        <div className="auth-form">
          <p role="alert">{getSessionRestoreErrorMessage(error)}</p>
          {error?.requestId && <p>Support reference {error.requestId}</p>}
          <button type="button" className="button button--primary" onClick={restoreSession}>Try Again</button>
          <Link to="/login" className="button button--secondary">Go to Sign In</Link>
        </div>
      </AuthLayout>
    )
  }
  return (
    <div className="startup-loader" role="status">
      <span className="startup-loader-mark" aria-hidden="true">
        <img src={logo} alt="" />
      </span>
      <strong>{BRANDING.name}</strong>
      <span className="sr-only">Loading your workspace</span>
    </div>
  )
}
