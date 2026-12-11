import { Navigate } from 'react-router-dom'
import SessionLoader from '../components/loading/SessionLoader.jsx'
import { useAuth } from '../hooks/useAuth.js'

export default function ProtectedRoute({ children }) {
  const { status } = useAuth()
  if (
    status === 'initializing' ||
    status === 'authenticating' ||
    status === 'refreshing'
  ) {
    return <SessionLoader />
  }
  if (status !== 'authenticated') return <Navigate to="/login" replace />
  return children
}
