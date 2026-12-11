import { useState } from 'react'
import { Link } from 'react-router-dom'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import FormInput from '../components/auth/FormInput.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import { validateEmail } from '../utils/authValidation.js'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  function handleSubmit(event) {
    event.preventDefault()
    const nextError = validateEmail(email)
    setError(nextError)
    if (!nextError) setSent(true)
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
          <p className="preview-note">
            Preview only: no email has been sent in this demo phase.
          </p>
          <Link className="button button--primary" to="/login">
            Back to Login
          </Link>
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit} noValidate>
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
          <LoadingButton type="submit">Send Reset Link</LoadingButton>
          <p className="auth-switch">
            <Link to="/login">Back to Login</Link>
          </p>
        </form>
      )}
    </AuthLayout>
  )
}
