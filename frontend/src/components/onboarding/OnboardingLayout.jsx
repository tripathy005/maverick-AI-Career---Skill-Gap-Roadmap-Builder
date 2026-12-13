import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'

export default function OnboardingLayout({ children, step, steps, onBack, onSignOut, busy }) {
  return (
    <main className="onboarding-page">
      <div className="onboarding-shell">
        <header className="onboarding-header">
          <Link to="/" className="brand-lockup">
            <img src={logo} alt="" className="brand-mark onboarding-logo" />
            <span>{BRANDING.name}</span>
          </Link>
          <p>{BRANDING.slogan}</p>
          {onSignOut ? <button type="button" className="onboarding-exit" disabled={busy} onClick={onSignOut}>
            Sign out
          </button> : <Link to="/dashboard" className="onboarding-exit">
            Back to dashboard
          </Link>}
        </header>
        <div className="onboarding-progress">
          <div className="onboarding-progress-top">
            <span>
              Step {Math.min(step + 1, steps.length)} of {steps.length}
            </span>
            <strong>{steps[Math.min(step, steps.length - 1)]}</strong>
          </div>
          <div className="stepper" aria-label="Onboarding progress">
            {steps.map((label, index) => (
              <div
                className={`stepper-item ${index === step ? 'is-current' : ''} ${index < step ? 'is-complete' : ''}`}
                key={label}
                aria-current={index === step ? 'step' : undefined}
              >
                <span aria-hidden="true">{index < step ? '✓' : index + 1}</span>
                <small>{label}</small>
              </div>
            ))}
          </div>
        </div>
        <section className="onboarding-card">{children}</section>
        {!onSignOut && <footer className="onboarding-footer">
          <button
            type="button"
            className="onboarding-back-home"
            onClick={onBack}
            disabled={step === 0 || !onBack}
          >
            <ArrowLeft aria-hidden="true" /> Back
          </button>
          <span>
            Your answers stay in memory until onboarding is connected to the
            backend.
          </span>
        </footer>}
      </div>
    </main>
  )
}
