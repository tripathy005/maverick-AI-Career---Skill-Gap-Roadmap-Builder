import { ArrowLeft, Check } from 'lucide-react'
import { useId } from 'react'
import { Link } from 'react-router-dom'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'

export default function OnboardingLayout({ children, step, steps, headingRef, description, onBack, onSignOut, busy }) {
  const stepCountId = useId()
  const position = step + 1
  const title = steps[step]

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
        <ol className="stepper" role="list" aria-label="Onboarding steps">
          {steps.map((label, index) => (
            <li
              className={`stepper-item${index === step ? ' is-current' : ''}${index < step ? ' is-complete' : ''}`}
              key={label}
              aria-current={index === step ? 'step' : undefined}
            >
              <span className="stepper-marker" aria-hidden="true">
                {index < step ? <Check size={16} strokeWidth={2} /> : index + 1}
              </span>
              <span className="stepper-label">{label}</span>
              {index < step && <span className="sr-only">Completed</span>}
            </li>
          ))}
        </ol>
        <section className="onboarding-card">
          <header className="onboarding-card-heading">
            <div className="onboarding-title-row">
              <p className="onboarding-step-count" id={stepCountId}>Step {position} of {steps.length}</p>
              {headingRef ? <h1 ref={headingRef} tabIndex={-1} aria-describedby={stepCountId}>{title}</h1> : <strong>{title}</strong>}
            </div>
            <progress className="onboarding-mobile-progress" value={position} max={steps.length}
              aria-label={`Onboarding progress for ${title}`} aria-valuetext={`Step ${position} of ${steps.length}`} />
            {description && <p className="onboarding-step-description">{description}</p>}
          </header>
          {children}
        </section>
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
