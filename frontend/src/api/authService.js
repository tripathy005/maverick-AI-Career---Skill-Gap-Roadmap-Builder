import {
  api,
  clearAccessToken,
  getCsrfToken,
  refreshAccessToken,
  setAccessToken,
  toApiError,
} from './apiClient.js'

export async function register(payload) {
  try {
    const response = await api.post('/auth/register/', payload)
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

export async function login(payload) {
  try {
    const token = await getCsrfToken()
    const response = await api.post('/auth/login/', payload, {
      headers: { 'X-CSRFToken': token },
    })
    if (!response.data?.access || !response.data?.user)
      throw new Error('The login response was invalid.')
    setAccessToken(response.data.access)
    return response.data
  } catch (error) {
    clearAccessToken()
    throw toApiError(error)
  }
}

export async function getCurrentUser() {
  try {
    const response = await api.get('/auth/me/')
    if (!response.data?.user)
      throw new Error('The current-user response was invalid.')
    return response.data.user
  } catch (error) {
    throw toApiError(error)
  }
}

export async function logout() {
  try {
    const token = await getCsrfToken()
    const response = await api.post(
      '/auth/logout/',
      {},
      { headers: { 'X-CSRFToken': token } },
    )
    return response.data
  } catch (error) {
    throw toApiError(error)
  } finally {
    clearAccessToken()
  }
}

export { refreshAccessToken }
