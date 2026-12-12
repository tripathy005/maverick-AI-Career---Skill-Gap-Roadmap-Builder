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
