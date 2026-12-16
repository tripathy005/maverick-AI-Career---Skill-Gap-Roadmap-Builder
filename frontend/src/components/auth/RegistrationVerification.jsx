import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { resendRegistrationCode } from '../../api/authService.js'
import { getAuthErrorMessage } from '../../utils/apiErrors.js'
import AuthLayout from './AuthLayout.jsx'
import AuthStatusMessage from './AuthStatusMessage.jsx'
import FormInput from './FormInput.jsx'
import LoadingButton from './LoadingButton.jsx'

const replacementErrors = ['OTP_EXPIRED', 'OTP_ATTEMPTS_EXCEEDED', 'OTP_UNAVAILABLE']
const restartErrors = ['OTP_RESTART_REQUIRED', 'OTP_ACCOUNT_UNAVAILABLE']

function otpDigits(value) {
  return value.replace(/[^0-9]/g, '').slice(0, 6)
}

export default function RegistrationVerification({ challenge, email, verify, onVerified, onBack }) {
  const [code, setCode] = useState('')
  const [error, setError] = useState(null)
  const [pending, setPending] = useState(null)
  const [remaining, setRemaining] = useState(challenge.resend_after)
  const deadline = useRef(0)
  const active = useRef(false)
  const input = useRef(null)
  const local = email.slice(0, email.lastIndexOf('@'))
  const maskedEmail = `${local[0]}•••${email.slice(email.lastIndexOf('@'))}`
  const restart = restartErrors.includes(error?.errorCode)
  const needsNewCode = replacementErrors.includes(error?.errorCode)
  const codeError = needsNewCode || error?.errorCode === 'OTP_INVALID'

  useEffect(() => {
    input.current?.focus()
    deadline.current = Date.now() + challenge.resend_after * 1000
    const timer = window.setInterval(() => {
      setRemaining(Math.max(0, Math.ceil((deadline.current - Date.now()) / 1000)))
    }, 250)
    return () => window.clearInterval(timer)
  }, [challenge.resend_after])

  function startCountdown(seconds) {
    if (!seconds) return
    deadline.current = Date.now() + seconds * 1000
    setRemaining(seconds)
  }

  async function submit(action) {
    if (active.current) return
    active.current = true
    setPending(action)
    setError(null)
    try {
      if (action === 'verify') {
        await verify({ challenge_id: challenge.challenge_id, code })
        onVerified()
      } else {
        const result = await resendRegistrationCode(challenge.challenge_id)
        startCountdown(result.resend_after)
        setCode('')
        toast.success('A new verification code was sent.', { id: 'registration' })
      }
    } catch (failure) {
      setError(failure)
      if (action === 'resend') startCountdown(failure.retryAfter)
      if (failure.errorCode === 'OTP_DELIVERY_FAILED') {
        toast.error('Could not send a verification code.', { id: 'registration' })
      }
    } finally {
      active.current = false
      setPending(null)
    }
  }

  function updateCode(value) {
    setCode(otpDigits(value))
    if (error?.errorCode === 'OTP_INVALID') setError(null)
  }

  const errorMessage = error && (
    error.errorCode?.startsWith('OTP_') ? error.message : getAuthErrorMessage(error)
  )

  return (
    <AuthLayout title="Verify your email" description={<>Enter the six-digit code sent to <span className="break-all">{maskedEmail}</span>.</>}>
      <form className="auth-form" onSubmit={(event) => {
        event.preventDefault()
        if (code.length === 6 && !restart && !needsNewCode) submit('verify')
      }} noValidate aria-busy={Boolean(pending)}>
        {errorMessage && !codeError && <AuthStatusMessage type="error">{errorMessage}</AuthStatusMessage>}
        <FormInput
          ref={input}
          id="registration-code"
          label="Verification code"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          value={code}
          onChange={(event) => updateCode(event.target.value)}
          onPaste={(event) => {
            event.preventDefault()
            updateCode(event.clipboardData.getData('text'))
          }}
          error={codeError ? errorMessage : undefined}
          disabled={Boolean(pending) || restart || needsNewCode}
        />
        <LoadingButton type="submit" loading={pending === 'verify'}
          disabled={Boolean(pending) || code.length !== 6 || restart || needsNewCode}>
          Verify Email
        </LoadingButton>
        <button type="button" className="button button--secondary"
          disabled={Boolean(pending) || remaining > 0 || restart} onClick={() => submit('resend')}>
          {pending === 'resend' ? 'Sending…' : remaining > 0 ? `Resend code in ${remaining}s` : 'Resend code'}
        </button>
        <button type="button" className="button button--secondary" disabled={Boolean(pending)} onClick={onBack}>
          Change email address
        </button>
        <p className="auth-switch">Already verified? <Link to="/login">Sign In</Link></p>
      </form>
    </AuthLayout>
  )
}
