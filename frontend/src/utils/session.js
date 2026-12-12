let accessToken = null
let authQueue = Promise.resolve()
let generation = 0
let pendingChanges = 0
const sessionEvents = new EventTarget()
const channel = typeof window.BroadcastChannel === 'function'
  ? new window.BroadcastChannel('maverick-auth-session')
  : null

export function subscribeToSessionChanges(onExpired, onRemoteChange) {
  sessionEvents.addEventListener('expired', onExpired)
  channel?.addEventListener('message', onRemoteChange)
  return () => {
    sessionEvents.removeEventListener('expired', onExpired)
    channel?.removeEventListener('message', onRemoteChange)
  }
}

export function announceSessionChange() {
  channel?.postMessage('session-changed')
}

export function expireSession() {
  generation += 1
  clearAccessToken()
  sessionEvents.dispatchEvent(new Event('expired'))
}

export const getSessionGeneration = () => generation
export const isSessionChanging = () => pendingChanges > 0

// Serialize requests that bootstrap CSRF or set/clear the refresh cookie.
export function queueAuthRequest(request) {
  const result = authQueue.then(() => {
    const locks = globalThis.navigator?.locks
    return locks ? locks.request('maverick-auth-session', () => request()) : request()
  })
  authQueue = result.catch(() => {})
  return result
}

export function changeSession(request) {
  generation += 1
  pendingChanges += 1
  return queueAuthRequest(request).finally(() => {
    pendingChanges -= 1
  })
}

export function getAccessToken() {
  return accessToken
}

export function isAccessTokenExpired(token) {
  try {
    const payload = token.split('.')[1].replaceAll('-', '+').replaceAll('_', '/')
    const { exp } = JSON.parse(atob(payload))
    return Number.isFinite(exp) && exp <= Date.now() / 1000
  } catch {
    return false
  }
}

export function setAccessToken(token) {
  accessToken = token || null
  return accessToken
}

export function clearAccessToken() {
  accessToken = null
}
