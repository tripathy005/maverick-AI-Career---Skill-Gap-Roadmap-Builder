export function getSafeErrorMessage(error) {
  if (error?.status === 403)
    return 'You don’t have permission to access this resource.'
  if (error?.status === 404) return 'This resource is unavailable.'
  if (error?.status === 409)
    return 'This information changed elsewhere. Review it before trying again.'
  if (error?.status === 429)
    return 'Too many requests. Please wait a moment and try again.'
  if ([500, 502, 503, 504].includes(error?.status))
    return 'The service is temporarily unavailable. Please try again shortly.'
  if (!error?.status)
    return 'We couldn’t connect to the service. Check your connection and try again.'
  return 'We couldn’t complete the request. Please try again.'
}
