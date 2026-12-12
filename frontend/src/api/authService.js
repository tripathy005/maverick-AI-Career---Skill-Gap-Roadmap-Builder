import {
  api,
  clearAccessToken,
  exchangeRefreshCookie,
  getCsrfToken,
  getPendingRefresh,
  refreshAccessToken,
  setAccessToken,
  toApiError,
} from './apiClient.js'
import { announceSessionChange, changeSession, expireSession, queueAuthRequest } from '../utils/session.js'

export async function register(payload) {
  try {
    const response = await api.post('/auth/register/', payload)
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

export function login(payload) {
  return changeSession(() => submitLogin(payload))
}

async function submitLogin(payload) {
  try {
    const token = await getCsrfToken()
    const response = await api.post('/auth/login/', payload, {
      headers: { 'X-CSRFToken': token },
    })
    if (!response.data?.access || !response.data?.user)
      throw new Error('The login response was invalid.')
    setAccessToken(response.data.access)
    announceSessionChange()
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

export function logout() {
  const inFlightRefresh = getPendingRefresh()
  return changeSession(async () => {
    const refreshedAccess = await inFlightRefresh?.catch(() => null)
    if (refreshedAccess) setAccessToken(refreshedAccess)
    await submitLogout()
    announceSessionChange()
  })
}

async function submitLogout() {
  async function postLogout() {
    const token = await getCsrfToken()
    const response = await api.post(
      '/auth/logout/',
      {},
      { headers: { 'X-CSRFToken': token } },
    )
    return response.data
  }
  try {
    try {
      return await postLogout()
    } catch (error) {
      if (error.status !== 401) throw error
    }
    try {
      setAccessToken(await exchangeRefreshCookie())
    } catch (error) {
      if (error.response?.status === 401) return
      throw error
    }
    return await postLogout()
  } catch (error) {
    throw toApiError(error)
  } finally {
    clearAccessToken()
  }
}

export { refreshAccessToken }

export function forgotPassword(email) {
  return queueAuthRequest(async () => {
    const token = await getCsrfToken()
    const response = await api.post('/auth/forgot-password/', { email }, {
      headers: { 'X-CSRFToken': token },
    })
    return response.data
  })
}

export function resetPassword(payload) {
  return changeSession(async () => {
    const token = await getCsrfToken()
    const response = await api.post('/auth/reset-password/', payload, {
      headers: { 'X-CSRFToken': token },
    })
    expireSession()
    announceSessionChange()
    return response.data
  })
}
