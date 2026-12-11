import { LockKeyhole } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function AccessDenied() {
  return (
    <div className="app-error-state" role="alert">
      <LockKeyhole aria-hidden="true" />
      <h2>Access unavailable</h2>
      <p>You don’t have permission to access this resource.</p>
      <Link className="button button--primary button--small" to="/dashboard">
        Back to Dashboard
      </Link>
    </div>
  )
}
