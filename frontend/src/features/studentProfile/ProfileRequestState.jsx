import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth.js'

export default function ProfileRequestState({ query, label = 'student profile' }) {
  const { logout } = useAuth()
  const navigate = useNavigate()

  async function signOut() {
    try {
      await logout()
      navigate('/login', { replace: true })
    } catch {
      navigate('/login', { replace: true, state: { message: 'Server sign-out could not be confirmed.' } })
    }
  }

  return <section className="student-request">
    <p role="alert">We couldn’t load your {label}. Try again to continue.</p>
    <button type="button" className="button button--primary" onClick={() => query.refetch()}>Try again</button>
    <button type="button" className="button button--secondary" onClick={signOut}>Sign out</button>
  </section>
}
