import { useState } from 'react'
import { Link } from 'react-router-dom'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import FormInput from '../components/auth/FormInput.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import PasswordInput from '../components/auth/PasswordInput.jsx'
import PasswordRequirements from '../components/auth/PasswordRequirements.jsx'
import { validateEmail, validatePassword } from '../utils/authValidation.js'

export default function Signup() {
  const [values, setValues] = useState({
    name: '',
    email: '',
    password: '',
    confirm: '',
  })
  const [errors, setErrors] = useState({})
  const [status, setStatus] = useState('')
  function update(field, value) {
    setValues((current) => ({ ...current, [field]: value }))
    setErrors((current) => ({ ...current, [field]: '' }))
    setStatus('')
  }
  function handleSubmit(event) {
    event.preventDefault()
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
    if (!Object.values(nextErrors).some(Boolean)) setStatus('preview')
  }
  return (
    <AuthLayout
      title="Create your account"
      description="Start turning your career goals into practical next steps."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {status === 'preview' && (
          <AuthStatusMessage>
            Preview only: account creation will be connected after the backend
            API contract is finalized.
          </AuthStatusMessage>
        )}
        <FormInput
          id="signup-name"
          label="Full name"
          type="text"
          autoComplete="name"
          placeholder="Your full name"
          value={values.name}
          onChange={(event) => update('name', event.target.value)}
          error={errors.name}
        />
        <FormInput
          id="signup-email"
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={values.email}
          onChange={(event) => update('email', event.target.value)}
          error={errors.email}
        />
        <PasswordInput
          id="signup-password"
          label="Password"
          autoComplete="new-password"
          placeholder="Create a password"
          value={values.password}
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
          onChange={(event) => update('confirm', event.target.value)}
          error={errors.confirm}
        />
        <LoadingButton type="submit">Create Account</LoadingButton>
        <p className="auth-switch">
          Already have an account? <Link to="/login">Sign In</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
