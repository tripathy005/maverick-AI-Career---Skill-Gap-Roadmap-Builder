import { Link } from 'react-router-dom'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import FormInput from '../components/auth/FormInput.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import PasswordInput from '../components/auth/PasswordInput.jsx'
import { validateEmail } from '../utils/authValidation.js'
import { useState } from 'react'

export default function Login() {
  const [values, setValues] = useState({ email: '', password: '' })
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
      email: validateEmail(values.email),
      password: values.password ? '' : 'Password is required.',
    }
    setErrors(nextErrors)
    if (!nextErrors.email && !nextErrors.password) setStatus('preview')
  }

  return (
    <AuthLayout
      title="Welcome back"
      description="Sign in to continue building your career roadmap."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {status === 'preview' && (
          <AuthStatusMessage>
            Preview only: sign-in will be connected after the backend
            authentication contract is finalized.
          </AuthStatusMessage>
        )}
        <FormInput
          id="login-email"
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={values.email}
          onChange={(event) => update('email', event.target.value)}
          error={errors.email}
        />
        <PasswordInput
          id="login-password"
          label="Password"
          autoComplete="current-password"
          placeholder="Enter your password"
          value={values.password}
          onChange={(event) => update('password', event.target.value)}
          error={errors.password}
        />
        <div className="auth-form-row">
          <Link to="/forgot-password">Forgot Password?</Link>
        </div>
        <LoadingButton type="submit">Sign In</LoadingButton>
        <p className="auth-switch">
          Don’t have an account? <Link to="/signup">Sign Up</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
