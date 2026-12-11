import { useState } from 'react'
import { Link } from 'react-router-dom'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import PasswordInput from '../components/auth/PasswordInput.jsx'
import PasswordRequirements from '../components/auth/PasswordRequirements.jsx'
import { validatePassword } from '../utils/authValidation.js'

export default function ResetPassword() {
  const [values, setValues] = useState({ password: '', confirm: '' })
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
      title="Reset Password"
      description="Choose a new password for your Maverick Skills account."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <AuthStatusMessage>
          Preview mode: reset-link validation and password changes will be
          handled by the backend.
        </AuthStatusMessage>
        {status === 'preview' && (
          <AuthStatusMessage type="success">
            Preview only: your password has not been changed.
          </AuthStatusMessage>
        )}
        <PasswordInput
          id="reset-password"
          label="New password"
          autoComplete="new-password"
          placeholder="Create a new password"
          value={values.password}
          onChange={(event) => update('password', event.target.value)}
          error={errors.password}
        />
        <PasswordRequirements value={values.password} />
        <PasswordInput
          id="reset-confirm"
          label="Confirm new password"
          autoComplete="new-password"
          placeholder="Repeat your new password"
          value={values.confirm}
          onChange={(event) => update('confirm', event.target.value)}
          error={errors.confirm}
        />
        <LoadingButton type="submit">Reset Password</LoadingButton>
        <p className="auth-switch">
          <Link to="/login">Back to Login</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
