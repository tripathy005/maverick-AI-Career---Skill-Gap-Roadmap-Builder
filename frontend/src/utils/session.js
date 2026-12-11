let accessToken = null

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
