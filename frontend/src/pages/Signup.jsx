import { useRef, useState } from 'react'
import { toast } from 'sonner'
import { Link, useNavigate } from 'react-router-dom'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import FormInput from '../components/auth/FormInput.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import PasswordInput from '../components/auth/PasswordInput.jsx'
import PasswordRequirements from '../components/auth/PasswordRequirements.jsx'
import RegistrationVerification from '../components/auth/RegistrationVerification.jsx'
import { validateEmail, validatePassword } from '../utils/authValidation.js'
import { getRegistrationErrorMessage, getFieldError } from '../utils/apiErrors.js'
import { useAuth } from '../hooks/useAuth.js'

export default function Signup() {
  const { register, verifyRegistration } = useAuth()
  const navigate = useNavigate()
  const submitting = useRef(false)
  const focusEmail = useRef(false)
  const [values, setValues] = useState({
    name: '',
    email: '',
    password: '',
    confirm: '',
  })
  const [errors, setErrors] = useState({})
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(false)
  const [challenge, setChallenge] = useState(null)
  function update(field, value) {
    setValues((current) => ({ ...current, [field]: value }))
    setErrors((current) => ({ ...current, [field]: '' }))
    setStatus('')
  }
  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting.current) return
    const nextErrors = {
      name: values.name.trim() ? '' : 'Full name is required.',
      email: validateEmail(values.email),
      password: validatePassword(values.password),
      confirm:
        values.confirm === values.password && values.confirm
          ? ''
          : 'Passwords must match.',
    }
    setErrors(nextErrors)
    if (Object.values(nextErrors).some(Boolean)) return
    submitting.current = true
    setLoading(true)
    setStatus('')
    try {
      const pending = await register({
        full_name: values.name.trim(),
        email: values.email.trim(),
        password: values.password,
        confirm_password: values.confirm,
      })
      setChallenge(pending)
    } catch (error) {
      setErrors({
        name: getFieldError(error, 'full_name'),
        email: getFieldError(error, 'email'),
        password: getFieldError(error, 'password'),
        confirm: getFieldError(error, 'confirm_password'),
      })
      setStatus(getRegistrationErrorMessage(error))
      if (!error.status || error.status >= 500) {
        toast.error('Could not send a verification code.', { id: 'registration' })
      }
    } finally {
      submitting.current = false
      setValues((current) => ({ ...current, password: '', confirm: '' }))
      setLoading(false)
    }
  }
  if (challenge) {
    return (
      <RegistrationVerification
        challenge={challenge}
        email={values.email.trim()}
        verify={verifyRegistration}
        onVerified={() => {
          toast.success('Email verified. Your account is ready.', { id: 'registration' })
          navigate('/onboarding', { replace: true })
        }}
        onBack={() => {
          focusEmail.current = true
          setChallenge(null)
        }}
      />
    )
  }
  return (
    <AuthLayout
      title="Create your account"
      description="Start turning your career goals into practical next steps."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {status && <AuthStatusMessage type="error">{status}</AuthStatusMessage>}
        <FormInput
          id="signup-name"
          label="Full name"
          type="text"
          autoComplete="name"
          placeholder="Your full name"
          value={values.name}
          disabled={loading}
          onChange={(event) => update('name', event.target.value)}
          error={errors.name}
        />
        <FormInput
          id="signup-email"
          ref={(element) => {
            if (element && focusEmail.current) {
              focusEmail.current = false
              element.focus()
            }
          }}
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={values.email}
          disabled={loading}
          onChange={(event) => update('email', event.target.value)}
          error={errors.email}
        />
        <PasswordInput
          id="signup-password"
          label="Password"
          autoComplete="new-password"
          placeholder="Create a password"
          value={values.password}
          disabled={loading}
          onChange={(event) => update('password', event.target.value)}
          error={errors.password}
        />
        <PasswordRequirements value={values.password} />
        <PasswordInput
          id="signup-confirm"
          label="Confirm password"
          autoComplete="new-password"
          placeholder="Repeat your password"
          value={values.confirm}
          disabled={loading}
          onChange={(event) => update('confirm', event.target.value)}
          error={errors.confirm}
        />
        <LoadingButton type="submit" loading={loading}>
          Send verification code
        </LoadingButton>
        <p className="auth-switch">
          Already have an account? <Link to="/login">Sign In</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
