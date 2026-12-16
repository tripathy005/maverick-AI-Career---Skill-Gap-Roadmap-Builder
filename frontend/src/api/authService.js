import {
  api,
  clearAccessToken,
  exchangeRefreshCookie,
  getCsrfToken,
  getPendingRefresh,
  getSessionRead,
  isRejectedRefresh,
  refreshAccessToken,
  sessionRequestError,
  setAccessToken,
  toApiError,
} from './apiClient.js'
import {
  announceSessionChange,
  changeSession,
  expireSession,
  getAccessToken,
  isAccessTokenExpired,
  queueAuthRequest,
} from '../utils/session.js'

const verificationEmailTimeout = 65_000

async function requestRegistrationCode(path, payload) {
  try {
    const token = await getCsrfToken()
    const response = await api.post(path, payload, {
      headers: { 'X-CSRFToken': token },
      timeout: verificationEmailTimeout,
    })
    if (response.status !== 202 || typeof response.data?.challenge_id !== 'string' ||
        !Number.isSafeInteger(response.data?.resend_after) || response.data.resend_after < 0) {
      throw new Error('The verification request could not be confirmed.')
    }
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

export function register(payload) {
  return requestRegistrationCode('/auth/register/', payload)
}

export function resendRegistrationCode(challengeId) {
  return requestRegistrationCode('/auth/register/resend/', { challenge_id: challengeId })
}

export function login(payload) {
  return changeSession(() => submitSignIn('/auth/login/', payload))
}

export function verifyRegistration(payload) {
  return changeSession(() => submitSignIn('/auth/register/verify/', payload))
}

async function submitSignIn(path, payload) {
  try {
    const token = await getCsrfToken()
    const response = await api.post(path, payload, {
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

async function getCurrentUser(isCurrent) {
  const data = await getSessionRead('/auth/me/', 'identity', isCurrent)
  if (!Number.isSafeInteger(data?.user?.id)) {
    throw sessionRequestError(new Error('The current-user response was invalid.'), 'identity')
  }
  return data.user
}

export async function restoreAuthSession(isCurrent) {
  const access = getAccessToken()
  if (access && !isAccessTokenExpired(access)) {
    try {
      return await getCurrentUser(isCurrent)
    } catch (error) {
      if (error.status !== 401 || !isCurrent()) throw error
    }
  }
  // Do not replay a rotation request when its outcome is unknown.
  await refreshAccessToken()
  return getCurrentUser(isCurrent)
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
      if (isRejectedRefresh(error)) return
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
