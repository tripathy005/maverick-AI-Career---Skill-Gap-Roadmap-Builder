export function getFieldError(error, field) {
  const value = error?.fieldErrors?.[field]
  if (Array.isArray(value)) return value[0] || ''
  return typeof value === 'string' ? value : ''
}

export function getAuthErrorKind(status, code) {
  if (!status) return 'network'
  if (status >= 500) return 'unavailable'
  if (status !== 403) return 'request'
  if (code === 'csrf_failed') return 'csrf'
  if (code === 'permission_denied') return 'permission'
  return 'forbidden'
}

export function parseRetryAfter(value, now = Date.now()) {
  if (typeof value !== 'string') return null
  const header = value.trim()
  const seconds = /^\d+$/.test(header)
    ? Number(header)
    : /^[A-Za-z]{3}, \d{2} [A-Za-z]{3} \d{4} \d{2}:\d{2}:\d{2} GMT$/.test(header)
      ? Math.ceil((Date.parse(header) - now) / 1000)
      : NaN
  return Number.isSafeInteger(seconds) && seconds > 0 &&
    Number.isSafeInteger(now + seconds * 1000) ? seconds : null
}

export function getRegistrationErrorMessage(error) {
  if (error?.errorCode === 'OTP_DELIVERY_FAILED') return error.message
  if (error?.code === 'ECONNABORTED' || error?.code === 'ETIMEDOUT') {
    return 'The request timed out. Wait a minute before requesting another code.'
  }
  if (!error?.status || error.status >= 500) {
    return 'We could not confirm your verification request. Please try again.'
  }
  return getAuthErrorMessage(error)
}

export function getAuthErrorMessage(error) {
  if (error?.status === 401) return 'The email or password is incorrect.'
  if (error?.kind === 'permission') return 'You do not have permission to complete this request.'
  if (error?.status === 403)
    return 'The security check failed. Please try again.'
  if (error?.status === 429)
    return 'Too many attempts. Please wait a moment and try again.'
  if (error?.status >= 500)
    return 'The service is temporarily unavailable. Please try again later.'
  if (!error?.status)
    return 'We could not reach the service. Check your connection and try again.'
  return error.message || 'We could not complete the request. Please try again.'
}

export function getSessionRestoreErrorMessage(error) {
  if (error?.kind === 'csrf') return 'The session security check failed.'
  if (error?.status === 403 || error?.status === 401) return 'The service refused to verify this session.'
  if (error?.status === 429) return 'Too many session checks. Wait before trying again.'
  if (error?.code === 'ECONNABORTED' || error?.code === 'ETIMEDOUT') return 'The session check took too long.'
  if (error?.code === 'ERR_NETWORK') return 'We could not reach the sign-in service. Check your connection.'
  if (error?.status >= 500) return 'The sign-in service is temporarily unavailable.'
  return 'The sign-in service returned an unexpected response.'
}
