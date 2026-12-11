import { ArrowLeft, Compass } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import logo from '../assets/logo.png'
import { BRANDING } from '../config/branding.js'
import { useAuth } from '../hooks/useAuth.js'

export default function NotFound() {
  const navigate = useNavigate()
  const { status } = useAuth()
  const authenticated = status === 'authenticated'
  const fallback = authenticated ? '/dashboard' : '/'
  function goBack() {
    const referrer = document.referrer
    const sameOrigin =
      referrer && new URL(referrer).origin === window.location.origin
    if (sameOrigin && window.history.length > 1) navigate(-1)
    else navigate(fallback, { replace: true })
  }
  return (
    <main className="not-found-page">
      <div className="not-found-card">
        <Link to="/" className="brand-lockup">
          <img src={logo} alt="" className="brand-mark" />
          <span>{BRANDING.name}</span>
        </Link>
        <div className="not-found-visual" aria-hidden="true">
          <Compass />
          <strong>404</strong>
        </div>
        <h1>Oops! Page not found.</h1>
        <p>
          The page you’re looking for may have been moved, removed or doesn’t
          exist.
        </p>
        <p className="not-found-support">
          Your career journey doesn’t have to stop here.
        </p>
        <div className="error-actions">
          <Link className="button button--primary" to={fallback}>
            {authenticated ? 'Back to Dashboard' : 'Back to Home'}
          </Link>
          <button
            type="button"
            className="button button--secondary"
            onClick={goBack}
          >
            <ArrowLeft aria-hidden="true" /> Go Back
          </button>
        </div>
        <small>{BRANDING.slogan}</small>
      </div>
    </main>
  )
}
