import { useEffect } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import OnboardingSkeleton from '../components/loading/OnboardingSkeleton.jsx'
import ProfileSkeleton from '../components/loading/ProfileSkeleton.jsx'
import SessionLoader from '../components/loading/SessionLoader.jsx'
import { LoadingSkeleton } from '../components/portal/DashboardComponents.jsx'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import ProfileRequestState from '../features/studentProfile/ProfileRequestState.jsx'
import { useAuth } from '../hooks/useAuth.js'
import { useProfileOptions, useStudentProfile } from '../hooks/useStudentProfile.js'

const requiresOptions = new Set(['/onboarding', '/profile'])

export default function ProtectedRoute({ starting, onReady }) {
  const { status } = useAuth()
  const location = useLocation()
  const path = location.pathname.replace(/\/+$/, '').toLowerCase() || '/'
  const profile = useStudentProfile()
  const preview = import.meta.env.DEV && new URLSearchParams(location.search).has('state')
  let destination = path
  if (profile.data) {
    if (!profile.data.completed) destination = '/onboarding'
    else if (path === '/' || (path === '/onboarding' && !preview)) destination = '/dashboard'
  }
  // These forms need options on first render, including after an in-app sign-in.
  const needsOptions = status === 'authenticated' && Boolean(profile.data) &&
    (requiresOptions.has(destination) || (starting && destination === '/dashboard'))
  const options = useProfileOptions(needsOptions)
  const required = !profile.data ? profile : needsOptions && !options.data ? options : null
  const pending = status === 'initializing' || (status === 'authenticated' && Boolean(required))
  const redirect = status === 'authenticated' && !required && destination !== path
  const ready = (status === 'unauthenticated' && path === '/') ||
    (status === 'authenticated' && !pending && !redirect)

  useEffect(() => {
    if (ready) onReady()
  }, [ready, onReady])

  if (status === 'authenticated' && required && (required.isPaused || (required.isError && !required.isFetching))) {
    return <ProfileRequestState query={required} label={required === profile ? 'student profile' : 'profile options'} />
  }
  if (status === 'unavailable') return <SessionLoader />
  if (!starting && pending && required === options) {
    if (destination === '/onboarding') return <OnboardingSkeleton />
    if (destination === '/profile') return <StudentLayout title="My Profile"><ProfileSkeleton /></StudentLayout>
  }
  const signIn = status === 'unauthenticated' && path !== '/'
  return (
    <>
      {starting && (pending || redirect || signIn) && <SessionLoader />}
      {!starting && pending && <LoadingSkeleton />}
      {signIn && <Navigate to="/login" replace />}
      {redirect && <Navigate to={destination} replace />}
      {ready && <Outlet />}
    </>
  )
}
