import { useLocation } from 'react-router-dom'
import AuthSkeleton from './AuthSkeleton.jsx'
import OnboardingSkeleton from './OnboardingSkeleton.jsx'
import PortalSkeleton from './PortalSkeleton.jsx'

export default function SessionLoader() {
  const { pathname } = useLocation()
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
