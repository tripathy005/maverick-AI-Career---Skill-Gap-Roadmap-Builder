import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'

export default function AuthLayout({
  title,
  description,
  children,
  asideTitle = 'A clearer path to your target role',
}) {
  return (
    <main className="auth-page">
      <div className="auth-shell">
        <section
          className="auth-aside"
          aria-label="Maverick Skills information"
        >
          <Link to="/" className="brand-lockup auth-brand">
            <img src={logo} alt="" className="brand-mark" />
            <span>{BRANDING.name}</span>
          </Link>
          <div className="auth-aside-copy">
            <p className="eyebrow">{BRANDING.slogan}</p>
            <h1>{asideTitle}</h1>
            <p>
              See the skills to develop, find useful learning resources, and
              keep your next steps in view.
            </p>
          </div>
        </section>
        <section className="auth-content">
          <Link to="/" className="auth-back-link">
            <ArrowLeft aria-hidden="true" /> Back to Home
          </Link>
          <div className="auth-card">
            <div className="auth-header">
              <p className="eyebrow">Your account</p>
              <h2>{title}</h2>
              <p>{description}</p>
            </div>
            {children}
          </div>
        </section>
      </div>
    </main>
  )
}
