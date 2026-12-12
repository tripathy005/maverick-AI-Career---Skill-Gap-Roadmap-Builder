import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth.js'
import AuthLayout from '../auth/AuthLayout.jsx'
import AuthSkeleton from './AuthSkeleton.jsx'
import OnboardingSkeleton from './OnboardingSkeleton.jsx'
import PortalSkeleton from './PortalSkeleton.jsx'

export default function SessionLoader() {
  const { pathname } = useLocation()
  const { status, restoreSession } = useAuth()
  if (status === 'unavailable') {
    return (
      <AuthLayout title="Could not restore your session">
        <div className="auth-form">
          <p role="alert">Try again to check your session, or go to sign in.</p>
          <button type="button" onClick={restoreSession}>Try again</button>
          <Link to="/login">Go to sign in</Link>
        </div>
      </AuthLayout>
    )
  }
  if (pathname === '/onboarding') return <OnboardingSkeleton />
  if (pathname === '/assessments') return <PortalSkeleton page="assessments" />
  if (
    ['/dashboard', '/learning', '/jobs', '/resume', '/profile'].includes(
      pathname,
    )
  ) {
    return <PortalSkeleton />
  }
  return <AuthSkeleton />
}
