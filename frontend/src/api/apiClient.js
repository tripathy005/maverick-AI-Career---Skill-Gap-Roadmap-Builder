import axios from 'axios'
import {
  clearAccessToken,
  getAccessToken,
  setAccessToken,
} from '../utils/session.js'

const configuredBaseUrl =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? 'http://localhost:8000/api/v1' : '')

function validateBaseUrl(value) {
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
  if (!parsed.pathname.replace(/\/$/, '').endsWith('/api/v1')) {
    throw new Error('The API base URL must end with /api/v1.')
  }
  return parsed
}

let apiBaseUrl = null
let apiConfigError = null
try {
  apiBaseUrl = validateBaseUrl(configuredBaseUrl)
} catch (error) {
  apiConfigError = error
}
const apiOrigin = apiBaseUrl?.origin || window.location.origin
const apiBase = apiBaseUrl?.toString().replace(/\/$/, '') || '/api/v1'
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

let csrfToken = null
let refreshPromise = null

function isAuthPath(url = '') {
  return [
    '/auth/csrf/',
    '/auth/login/',
    '/auth/register/',
    '/auth/token/refresh/',
    '/auth/logout/',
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
  apiError.fieldErrors = data?.errors || {}
  apiError.code = error.code
  return apiError
}

export async function getCsrfToken() {
  if (apiConfigError) throw apiConfigError
  const response = await api.get('/auth/csrf/')
  if (!response.data?.csrfToken)
    throw new Error('The security token response was invalid.')
  csrfToken = response.data.csrfToken
  return csrfToken
}

export async function refreshAccessToken() {
  if (refreshPromise) return refreshPromise
  refreshPromise = (async () => {
    const token = await getCsrfToken()
    const response = await refreshClient.post(
      '/auth/token/refresh/',
      {},
      { headers: { 'X-CSRFToken': token } },
    )
    if (!response.data?.access)
      throw new Error('The session response was invalid.')
    setAccessToken(response.data.access)
    return response.data.access
  })()
    .catch((error) => {
      clearAccessToken()
      throw toApiError(error)
    })
    .finally(() => {
      refreshPromise = null
    })
  return refreshPromise
}

api.interceptors.request.use((config) => {
  const requestUrl = new URL(config.url || '', config.baseURL || apiOrigin)
  if (requestUrl.origin !== apiOrigin) return config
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
      !original._authRetry &&
      ['get', 'head', 'options'].includes(method) &&
      !isAuthPath(original.url)
    if (error.response?.status === 401 && canRetry) {
      original._authRetry = true
      try {
        await refreshAccessToken()
        return api(original)
      } catch {
        clearAccessToken()
      }
    }
    return Promise.reject(toApiError(error))
  },
)

export { api, clearAccessToken, setAccessToken }
