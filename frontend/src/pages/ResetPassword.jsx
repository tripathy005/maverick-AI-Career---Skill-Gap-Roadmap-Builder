import { useState } from 'react'
import { toast } from 'sonner'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import AuthLayout from '../components/auth/AuthLayout.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import LoadingButton from '../components/auth/LoadingButton.jsx'
import PasswordInput from '../components/auth/PasswordInput.jsx'
import PasswordRequirements from '../components/auth/PasswordRequirements.jsx'
import { validatePassword } from '../utils/authValidation.js'
import { resetPassword } from '../api/authService.js'
import { getFieldError, getAuthErrorMessage } from '../utils/apiErrors.js'

export default function ResetPassword() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const uid = searchParams.get('uid')
  const token = searchParams.get('token')
  const [values, setValues] = useState({ password: '', confirm: '' })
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
    if (!uid || !token || loading) return
    const nextErrors = {
      password: validatePassword(values.password),
      confirm:
        values.confirm === values.password && values.confirm
          ? ''
          : 'Passwords must match.',
    }
    setErrors(nextErrors)
    if (Object.values(nextErrors).some(Boolean)) return
    setLoading(true)
    try {
      await resetPassword({ uid, token, password: values.password, confirm_password: values.confirm })
      toast.success('Password reset successfully.', { id: 'password-reset' })
      navigate('/login', { replace: true, state: { message: 'Password reset successful. Sign in with your new password.' } })
    } catch (caughtError) {
      setErrors({
        password: getFieldError(caughtError, 'password'),
        confirm: getFieldError(caughtError, 'confirm_password'),
      })
      setStatus(caughtError.fieldErrors?.token ? 'This reset link is invalid or expired. Request a new link.' : getAuthErrorMessage(caughtError))
      if (!caughtError.status || caughtError.status >= 500) {
        toast.error('Could not reset the password. Try again.', { id: 'password-reset' })
      }
    } finally {
      setValues({ password: '', confirm: '' })
      setLoading(false)
    }
  }
  return (
    <AuthLayout
      title="Reset Password"
      description="Choose a new password for your Maverick Skills account."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {(!uid || !token) && <AuthStatusMessage type="error">This reset link is incomplete. Request a new link.</AuthStatusMessage>}
        {status && <AuthStatusMessage type="error">{status}</AuthStatusMessage>}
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
        <LoadingButton type="submit" loading={loading} disabled={!uid || !token}>Reset Password</LoadingButton>
        <p className="auth-switch">
          <Link to="/forgot-password">Request a new link</Link> · <Link to="/login">Back to Login</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
