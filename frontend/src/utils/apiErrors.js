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
  if (error?.code === 'ECONNABORTED' || error?.code === 'ETIMEDOUT') {
    return 'The registration request timed out. It may have completed. Try signing in before submitting again.'
  }
  if (!error?.status || error.status >= 500) {
    return 'We could not confirm registration. Try signing in before submitting again.'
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
