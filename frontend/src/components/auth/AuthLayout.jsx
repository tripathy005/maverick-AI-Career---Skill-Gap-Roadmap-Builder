import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'

export default function AuthLayout({
  title,
  description,
  children,
  asideTitle = 'A clearer path starts with one step.',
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
              Build confidence through focused learning, practical steps and a
              roadmap shaped around your career goals.
            </p>
          </div>
          <div className="auth-aside-orbit" aria-hidden="true">
            <span />
            <span />
            <span />
            <strong>+</strong>
          </div>
          <p className="auth-aside-footnote">
            Career development, made more manageable.
          </p>
        </section>
        <section className="auth-content">
          <Link to="/" className="auth-back-link">
            <ArrowLeft aria-hidden="true" /> Back to Home
          </Link>
          <div className="auth-card">
            <div className="auth-header">
              <p className="eyebrow">{BRANDING.name}</p>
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
