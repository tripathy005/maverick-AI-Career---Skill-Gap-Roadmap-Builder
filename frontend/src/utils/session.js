let accessToken = null
let authQueue = Promise.resolve()
let generation = 0
let pendingChanges = 0

export const getSessionGeneration = () => generation
export const isSessionChanging = () => pendingChanges > 0

// Serialize requests that bootstrap CSRF or set/clear the refresh cookie.
export function queueAuthRequest(request) {
  const result = authQueue.then(request)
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

export function setAccessToken(token) {
  accessToken = token || null
  return accessToken
}

export function clearAccessToken() {
  accessToken = null
}
