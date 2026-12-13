import axios from 'axios'
import { getAuthErrorKind, parseRetryAfter } from '../utils/apiErrors.js'
import {
  clearAccessToken,
  expireSession,
  getAccessToken,
  getSessionGeneration,
  isAccessTokenExpired,
  isSessionChanging,
  queueAuthRequest,
  setAccessToken,
} from '../utils/session.js'

const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim() ||
  (import.meta.env.DEV ? 'http://localhost:8000/api/v1' : '')

function validateBaseUrl(value) {
  if (value.replace(/\/+$/, '') === '/api/v1') return '/api/v1'
  let parsed
  try {
    parsed = new URL(value)
  } catch {
    throw new Error('The API configuration is invalid.')
  }

  const isLocalHttp =
    parsed.protocol === 'http:' &&
    ['localhost', '127.0.0.1'].includes(parsed.hostname)
  if (parsed.protocol !== 'https:' && !(import.meta.env.DEV && isLocalHttp)) {
    throw new Error('The API must use HTTPS outside local development.')
  }
  if (parsed.username || parsed.password || parsed.search || parsed.hash ||
      parsed.pathname.replace(/\/+$/, '') !== '/api/v1') {
    throw new Error('The API base URL must end with /api/v1.')
  }
  return `${parsed.origin}/api/v1`
}

const apiBase = validateBaseUrl(configuredBaseUrl)
const apiOrigin = apiBase === '/api/v1' ? window.location.origin : new URL(apiBase).origin
const api = axios.create({
  baseURL: apiBase,
  timeout: 10000,
  withCredentials: true,
  headers: { Accept: 'application/json' },
  responseType: 'json',
  transitional: { silentJSONParsing: false },
})
const refreshClient = axios.create({
  baseURL: apiBase,
  timeout: 10000,
  withCredentials: true,
  headers: { Accept: 'application/json' },
  responseType: 'json',
})

let pendingRefresh = null

export const getPendingRefresh = () => pendingRefresh?.promise

function isAuthPath(url = '') {
  return [
    '/auth/csrf/',
    '/auth/login/',
    '/auth/register/',
    '/auth/token/refresh/',
    '/auth/logout/',
    '/auth/forgot-password/',
    '/auth/reset-password/',
  ].some((path) => url.endsWith(path))
}

export function toApiError(error) {
  if (error?.name === 'ApiError') return error
  const response = error.response
  const data = response?.data
  const apiError = new Error(
    data?.message ||
      (response
        ? 'The API request could not be completed.'
        : 'The API could not be reached.'),
  )
  apiError.name = 'ApiError'
  apiError.status = response?.status
  apiError.kind = getAuthErrorKind(response?.status, response?.headers?.['x-auth-error'])
  if (response?.status === 429) {
    apiError.retryAfter = parseRetryAfter(response.headers?.['retry-after'])
  }
  const requestId = response?.headers?.['x-request-id']
  if (typeof requestId === 'string' && /^[a-f0-9]{32}$/.test(requestId)) {
    apiError.requestId = requestId
  }
  apiError.fieldErrors = data?.errors || {}
  apiError.code = error.code
  // Backend business error code, for example ROADMAP_NOT_FOUND.
  apiError.errorCode = typeof data?.error_code === 'string' ? data.error_code : undefined
  return apiError
}

export async function getCsrfToken() {
  const response = await api.get('/auth/csrf/')
  if (!response.data?.csrfToken)
    throw new Error('The security token response was invalid.')
  return response.data.csrfToken
}

// The caller holds the auth queue while exchanging and rotating the cookie.
export async function exchangeRefreshCookie() {
  const token = await getCsrfToken()
  const response = await refreshClient.post(
    '/auth/token/refresh/',
    {},
    { headers: { 'X-CSRFToken': token } },
  )
  if (!response.data?.access)
    throw new Error('The session response was invalid.')
  return response.data.access
}

export async function refreshAccessToken() {
  if (isSessionChanging()) throw new Error('The session is changing.')
  const generation = getSessionGeneration()
  if (pendingRefresh?.generation === generation) return pendingRefresh.promise
  const promise = queueAuthRequest(async () => {
    const access = await exchangeRefreshCookie()
    if (generation === getSessionGeneration()) setAccessToken(access)
    return access
  })
    .catch((error) => {
      const apiError = toApiError(error)
      if (apiError.status === 401 && generation === getSessionGeneration()) clearAccessToken()
      throw apiError
    })
    .finally(() => {
      if (pendingRefresh?.promise === promise) pendingRefresh = null
    })
  pendingRefresh = { generation, promise }
  return promise
}

api.interceptors.request.use(async (config) => {
  const requestUrl = new URL(api.getUri(config), window.location.origin)
  if (requestUrl.origin !== apiOrigin) return config
  const generation = getSessionGeneration()
  if (config._authRetry && config._sessionGeneration !== generation) {
    throw new Error('The session changed before the request could be retried.')
  }
  config._sessionGeneration = generation
  const previousToken = getAccessToken()
  if (previousToken && !isAuthPath(config.url) && !isSessionChanging() && isAccessTokenExpired(previousToken)) {
    try {
      await refreshAccessToken()
    } catch (error) {
      if (error.status === 401 && generation === getSessionGeneration()) expireSession()
      throw error
    }
    if (generation !== getSessionGeneration()) throw new Error('The session changed before the request was sent.')
  }
  const token = getAccessToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    const method = original?.method?.toLowerCase()
    const canRetry =
      original &&
      original._sessionGeneration !== undefined &&
      !original._authRetry &&
      original._sessionGeneration === getSessionGeneration() &&
      !isSessionChanging() &&
      ['get', 'head', 'options'].includes(method) &&
      !isAuthPath(original.url)
    if (error.response?.status === 401 && canRetry) {
      original._authRetry = true
      try {
        const current = getAccessToken()
        if (!current || original.headers.get('Authorization') === `Bearer ${current}`) {
          await refreshAccessToken()
        }
        if (original._sessionGeneration === getSessionGeneration()) {
          return api(original)
        }
      } catch (refreshError) {
        if (refreshError.status === 401 && original._sessionGeneration === getSessionGeneration()) {
          expireSession()
        }
      }
    }
    return Promise.reject(toApiError(error))
  },
)

export { api, clearAccessToken, setAccessToken }
