import { api, toApiError } from './apiClient.js'

const MAX_RECOMMENDATION_PAGES = 5

async function request(call) {
  try {
    return (await call()).data
  } catch (error) {
    throw toApiError(error)
  }
}

// All recommended videos and courses for the student's role (the API pages them 20 at a time).
export async function getRecommendations(signal) {
  const first = await request(() => api.get('/resources/recommendations/', { signal }))
  const results = [...(first.results || [])]
  let next = first.next
  for (let page = 2; next && page <= MAX_RECOMMENDATION_PAGES; page += 1) {
    const data = await request(() => api.get('/resources/recommendations/', { params: { page }, signal }))
    results.push(...(data.results || []))
    next = data.next
  }
  return { ...first, results }
}

export function getLibrary(signal) {
  return request(() => api.get('/resources/library/', { signal }))
}

// action: "save" | "unsave" | "start" | "complete"
export function resourceActivity(resourceId, action) {
  return request(() => api.post(`/resources/${resourceId}/activity/`, { action }))
}

export function requestResourceSearch() {
  return request(() => api.post('/resources/search/', {}))
}

export function getResourceSearchStatus(requestId) {
  return request(() => api.get(`/resources/search/${requestId}/`))
}
