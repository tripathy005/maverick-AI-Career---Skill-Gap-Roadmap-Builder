import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import OnboardingLayout from '../../components/onboarding/OnboardingLayout.jsx'
import { useAuth } from '../../hooks/useAuth.js'
import { useProfileOptions, useSaveStudentProfile, useStudentProfile } from '../../hooks/useStudentProfile.js'
import CertificateDocuments from './CertificateDocuments.jsx'
import { ProfileFields, ProfileValues } from './ProfileFields.jsx'
import ResumeDocuments from './ResumeDocuments.jsx'
import { errorText, sections, sectionValues, validationErrors } from './fields.js'

const steps = [...sections.map((section) => section.title), 'Review']
const stepDescriptions = [
  'Start with your education and work experience.',
  'Choose the role you want your roadmap to prepare you for.',
  'Add the languages, tools and projects you already know.',
  'Choose how long you plan to prepare for your target role.',
  'Check your details and add an optional resume before you finish.',
]

function Wizard({ profile, options }) {
  const { logout } = useAuth()
  const save = useSaveStudentProfile()
  const navigate = useNavigate()
  const [values, setValues] = useState(() => Object.assign({}, ...sections.map((section) => sectionValues(section, profile))))
  const [step, setStep] = useState(0)
  const [errors, setErrors] = useState({})
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [resumeBusy, setResumeBusy] = useState(false)
  const [certificatesBusy, setCertificatesBusy] = useState(false)
  const [certificatesOpened, setCertificatesOpened] = useState(false)
  const [reviewOpened, setReviewOpened] = useState(false)
  const saving = useRef(false)
  const heading = useRef(null)
  const section = sections[step]
  const isCertificateStep = section?.fields.some(({ name }) => name === 'certifications')
  const documentBusy = resumeBusy || certificatesBusy

  useEffect(() => { heading.current?.focus() }, [step])

  function update(name, value) {
    setValues((current) => ({
      ...current, [name]: value,
      ...(name === 'career_domain' && value !== current.career_domain ? { target_job_role: '' } : {}),
      ...(name === 'has_previous_projects' && !value ? { projects: [] } : {}),
    }))
    setErrors((current) => ({ ...current, [name]: undefined }))
  }

  async function submit(event) {
    event.preventDefault()
    if (saving.current || documentBusy) return
    if (section) {
      const issues = validationErrors(section, values, options)
      setErrors(issues)
      if (!Object.keys(issues).length) {
        if (step + 1 === sections.length) setReviewOpened(true)
        if (sections[step + 1]?.fields.some(({ name }) => name === 'certifications')) setCertificatesOpened(true)
        setStep(step + 1)
      }
      return
    }
    const issues = Object.assign({}, ...sections.map((item) => validationErrors(item, values, options)))
    if (Object.keys(issues).length) {
      setErrors(issues)
      setStep(sections.findIndex((item) => item.fields.some(({ name }) => issues[name])))
      return
    }
    saving.current = true
    setBusy(true)
    setNotice('')
    try {
      const result = await save(values, Boolean(profile))
      if (result.completed) {
        toast.success('Onboarding completed.', { id: 'student-onboarding' })
        navigate('/dashboard', { replace: true })
      }
      else setNotice('Your information was saved. Complete the required fields to continue.')
    } catch (error) {
      const issues = error.fieldErrors ?? {}
      const failedStep = sections.findIndex((item) => item.fields.some(({ name }) => issues[name]))
      setErrors(issues)
      if (failedStep >= 0) setStep(failedStep)
      const general = errorText(Object.fromEntries(Object.entries(issues).filter(([name]) =>
        !sections.some((item) => item.fields.some((field) => field.name === name)))))
      setNotice(general || (failedStep >= 0 ? 'Review the highlighted fields.' : 'We couldn’t confirm your save. Your answers are still here.'))
      if (failedStep < 0 && !general) toast.error('Could not complete onboarding. Try again.', { id: 'student-onboarding' })
    } finally {
      saving.current = false
      setBusy(false)
    }
  }

  async function signOut() {
    try {
      await logout()
      navigate('/login', { replace: true })
    } catch {
      navigate('/login', { replace: true, state: { message: 'Server sign-out could not be confirmed.' } })
    }
  }

  return <OnboardingLayout step={step} steps={steps} headingRef={heading} description={stepDescriptions[step]}
    onSignOut={signOut} busy={busy || documentBusy}>
    <form className="student-form onboarding-form" onSubmit={submit} noValidate>
      {notice && <p className="student-error" role="alert">{notice}</p>}
      <fieldset disabled={busy}>
        {section ? <ProfileFields section={section} values={values} options={options} update={update} errors={errors} />
          : <div className="onboarding-review">
            {sections.map((item) => <section key={item.title} className="student-review">
              <h2>{item.title}</h2>
              <ProfileValues section={item} values={values} options={options} detailed review />
            </section>)}
          </div>}
        {certificatesOpened && <div hidden={!isCertificateStep}>
          <CertificateDocuments onboarding onBusy={setCertificatesBusy} />
        </div>}
        {reviewOpened && <div hidden={Boolean(section)}>
          <ResumeDocuments onboarding onBusy={setResumeBusy} />
        </div>}
        <div className="student-actions">
          {step > 0 && <button type="button" className="button button--secondary" disabled={documentBusy}
            onClick={() => setStep(step - 1)}><ArrowLeft aria-hidden="true" /> Back</button>}
          <button type="submit" className="button button--primary" disabled={busy || documentBusy} aria-busy={busy}>
            {busy ? 'Saving…' : section ? 'Continue' : 'Complete onboarding'}
            {section && <ArrowRight aria-hidden="true" />}
          </button>
        </div>
      </fieldset>
    </form>
  </OnboardingLayout>
}

export default function OnboardingForm() {
  const profile = useStudentProfile()
  const options = useProfileOptions()
  return <Wizard profile={profile.data.profile} options={options.data} />
}
