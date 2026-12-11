export function getFieldError(error, field) {
  const value = error?.fieldErrors?.[field]
  if (Array.isArray(value)) return value[0] || ''
  return typeof value === 'string' ? value : ''
}

export function getAuthErrorMessage(error) {
  if (error?.status === 401) return 'The email or password is incorrect.'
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
