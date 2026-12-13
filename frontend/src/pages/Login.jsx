import { useState } from 'react'
import { toast } from 'sonner'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import FormInput from '../components/auth/FormInput.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import PasswordInput from '../components/auth/PasswordInput.jsx'
import { validateEmail } from '../utils/authValidation.js'
import { getAuthErrorMessage, getFieldError } from '../utils/apiErrors.js'
import { useAuth } from '../hooks/useAuth.js'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [values, setValues] = useState({ email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(false)

  function update(field, value) {
    setValues((current) => ({ ...current, [field]: value }))
    setErrors((current) => ({ ...current, [field]: '' }))
    setStatus('')
  }
  async function handleSubmit(event) {
    event.preventDefault()
    const nextErrors = {
      email: validateEmail(values.email),
      password: values.password ? '' : 'Password is required.',
    }
    setErrors(nextErrors)
    if (nextErrors.email || nextErrors.password) return
    setLoading(true)
    setStatus('')
    try {
      await login({ email: values.email.trim(), password: values.password })
      toast.success('Signed in.', { id: 'sign-in' })
      navigate('/dashboard', { replace: true })
    } catch (error) {
      setErrors({
        email: getFieldError(error, 'email'),
        password: getFieldError(error, 'password'),
      })
      setStatus(getAuthErrorMessage(error))
      if (!error.status || error.status >= 500) toast.error('Could not sign in. Try again.', { id: 'sign-in' })
    } finally {
      setValues((current) => ({ ...current, password: '' }))
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      title="Sign in"
      description="Sign in to continue building your career roadmap."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {(status || location.state?.message) && (
          <AuthStatusMessage type={status ? 'error' : 'success'}>
            {status || location.state.message}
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
        <LoadingButton type="submit" loading={loading}>
          Sign In
        </LoadingButton>
        <p className="auth-switch">
          Don’t have an account? <Link to="/signup">Sign Up</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
