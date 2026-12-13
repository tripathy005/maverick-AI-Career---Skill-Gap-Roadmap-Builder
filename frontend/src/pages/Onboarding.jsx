import { ArrowRight, ClipboardCheck, Route as RouteIcon } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import OnboardingForm from '../features/studentProfile/OnboardingForm.jsx'
import { useAuth } from '../hooks/useAuth.js'
import {
  useOnboardingForm,
  onboardingSteps,
} from '../hooks/useOnboardingForm.js'
import OnboardingLayout from '../components/onboarding/OnboardingLayout.jsx'
import {
  CareerGoalStep,
  EducationStep,
  PreferencesStep,
  ReviewStep,
  SkillsStep,
} from '../components/onboarding/OnboardingSteps.jsx'

export default function Onboarding() {
  const [params] = useSearchParams()
  return import.meta.env.DEV && params.has('state') ? <OnboardingPreview /> : <OnboardingForm />
}

function OnboardingPreview() {
  const { user } = useAuth()
  const form = useOnboardingForm()
  const firstName = user?.full_name?.split(' ')[0] || 'there'

  if (form.submitted)
    return (
      <OnboardingLayout step={4} steps={onboardingSteps}>
        <div className="onboarding-complete">
          <span className="onboarding-complete-icon">
            <ClipboardCheck aria-hidden="true" />
          </span>
          <p className="eyebrow">Development preview</p>
          <h2>Your starting point is ready to review.</h2>
          <p>
            Thanks, {firstName}. In the complete experience, this information
            will prepare your initial skill assessment and future roadmap.
          </p>
          <div className="preview-next-steps">
            <div>
              <RouteIcon aria-hidden="true" />
              <strong>Next: Initial Skill Assessment</strong>
              <span>This page is not implemented yet.</span>
            </div>
            <div>
              <ClipboardCheck aria-hidden="true" />
              <strong>Then: Skill Gap Analysis</strong>
              <span>Results will come from verified assessments.</span>
            </div>
          </div>
          <Link className="button button--secondary" to="/assessments">
            Start Initial Assessment <ArrowRight aria-hidden="true" />
          </Link>
        </div>
      </OnboardingLayout>
    )

  const stepContent = [
    <EducationStep key="education" values={form.values} update={form.update} />,
    <CareerGoalStep
      key="career"
      values={form.values}
      errors={form.errors}
      update={form.update}
    />,
    <SkillsStep
      key="skills"
      values={form.values}
      errors={form.errors}
      update={form.update}
      toggleSkill={form.toggleSkill}
    />,
    <PreferencesStep
      key="preferences"
      values={form.values}
      errors={form.errors}
      update={form.update}
    />,
    <ReviewStep
      key="review"
      values={form.values}
      goTo={form.goTo}
      onSubmit={form.submitPreview}
      submitting={form.submitting}
    />,
  ]

  return (
    <OnboardingLayout
      step={form.step}
      steps={onboardingSteps}
      onBack={form.back}
    >
      <div className="onboarding-welcome">
        <p className="eyebrow">Welcome, {firstName}</p>
        <h1>Let&apos;s personalize your career journey</h1>
        <p>
          Tell us about your education, skills and career goals so we can
          prepare a learning experience tailored to you.
        </p>
      </div>
      {stepContent[form.step]}
      {form.step < 4 && (
        <div className="onboarding-actions">
          <button
            type="button"
            className="button button--secondary"
            onClick={form.back}
            disabled={form.step === 0}
          >
            Back
          </button>
          <button
            type="button"
            className="button button--primary"
            onClick={form.next}
          >
            {form.step === 3 ? 'Review details' : 'Continue'}{' '}
            <ArrowRight aria-hidden="true" />
          </button>
        </div>
      )}
      {form.step === 4 && (
        <div className="onboarding-actions">
          <button
            type="button"
            className="button button--secondary"
            onClick={form.back}
          >
            Back to edit
          </button>
        </div>
      )}
    </OnboardingLayout>
  )
}
