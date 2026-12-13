import { Navigate, Outlet, useLocation } from 'react-router-dom'
import SessionLoader from '../components/loading/SessionLoader.jsx'
import ProfileRequestState from '../features/studentProfile/ProfileRequestState.jsx'
import { useAuth } from '../hooks/useAuth.js'
import { useProfileOptions, useStudentProfile } from '../hooks/useStudentProfile.js'

const requiresOptions = new Set(['/onboarding', '/dashboard', '/profile'])

export default function ProtectedRoute() {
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
  const needsOptions = status === 'authenticated' && Boolean(profile.data) && requiresOptions.has(destination)
  const options = useProfileOptions(needsOptions)
  const required = !profile.data ? profile : needsOptions && !options.data ? options : null

  if (status === 'unauthenticated') return path === '/' ? <Outlet /> : <Navigate to="/login" replace />
  if (status === 'authenticated' && required && (required.isPaused || (required.isError && !required.isFetching))) {
    return <ProfileRequestState query={required} label={required === profile ? 'student profile' : 'profile options'} />
  }
  if (status !== 'authenticated' || required) return <SessionLoader />
  if (destination !== path) return <Navigate to={destination} replace />
  return <Outlet />
}
