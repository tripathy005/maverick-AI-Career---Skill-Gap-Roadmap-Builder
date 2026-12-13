import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import FormInput from '../components/auth/FormInput.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import { validateEmail } from '../utils/authValidation.js'
import { forgotPassword } from '../api/authService.js'
import { getAuthErrorMessage } from '../utils/apiErrors.js'
import { useEffect, useRef, useState } from 'react'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  const [loading, setLoading] = useState(false)
  const [requestError, setRequestError] = useState('')
  const [retryAt, setRetryAt] = useState(0)
  const [secondsLeft, setSecondsLeft] = useState(0)
  const submitting = useRef(false)
  const retryDeadline = useRef(0)

  useEffect(() => {
    if (!retryAt) return
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((retryAt - Date.now()) / 1000))
      setSecondsLeft(remaining)
      if (!remaining) setRetryAt(0)
    }, 1000)
    return () => window.clearInterval(timer)
  }, [retryAt])

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting.current || retryDeadline.current > Date.now()) return
    const nextError = validateEmail(email)
    setError(nextError)
    if (nextError) return
    submitting.current = true
    setLoading(true)
    setRequestError('')
    try {
      await forgotPassword(email.trim())
      toast.info('Request received. Eligible accounts will receive a reset link.', { id: 'password-recovery' })
      setSent(true)
    } catch (caughtError) {
      if (caughtError.status === 429 && caughtError.retryAfter) {
        retryDeadline.current = Date.now() + caughtError.retryAfter * 1000
        setRetryAt(retryDeadline.current)
        setSecondsLeft(caughtError.retryAfter)
      }
      setRequestError(getAuthErrorMessage(caughtError))
      if (!caughtError.status || caughtError.status >= 500) {
        toast.error('Could not submit the recovery request.', { id: 'password-recovery' })
      }
    } finally {
      submitting.current = false
      setLoading(false)
    }
  }
  return (
    <AuthLayout
      title="Forgot Password?"
      description="Enter your registered email address and we’ll explain the next step."
    >
      {sent ? (
        <div className="auth-form">
          <AuthStatusMessage type="success">
            If an eligible account exists for this email address, you will
            receive a password reset link.
          </AuthStatusMessage>
          <Link className="button button--primary" to="/login">
            Back to Login
          </Link>
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          {requestError && <AuthStatusMessage type="error">{requestError}</AuthStatusMessage>}
          <FormInput
            id="forgot-email"
            label="Email address"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
              setError('')
            }}
            error={error}
          />
          <LoadingButton type="submit" loading={loading} disabled={secondsLeft > 0}>
            {secondsLeft > 0 ? `Try again in ${secondsLeft}s` : 'Send Reset Link'}
          </LoadingButton>
          <p className="auth-switch">
            <Link to="/login">Back to Login</Link>
          </p>
        </form>
      )}
    </AuthLayout>
  )
}
