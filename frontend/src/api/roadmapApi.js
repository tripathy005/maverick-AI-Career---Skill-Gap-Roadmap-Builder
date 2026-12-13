import { api, toApiError } from './apiClient.js'

// Roadmap creation may call the AI provider (up to ~90 s on the backend), so it gets a longer timeout.
const ROADMAP_CREATE_TIMEOUT_MS = 120000

async function request(call) {
  try {
    const response = await call()
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

export function getOnboardingStatus() {
  return request(() => api.get('/onboarding/profile/'))
}

export function getCurrentRoadmap() {
  return request(() => api.get('/roadmaps/current/'))
}

export function createRoadmap() {
  // The backend uses the target role from the student's onboarding profile.
  return request(() =>
    api.post('/roadmaps/', {}, { timeout: ROADMAP_CREATE_TIMEOUT_MS }),
  )
}

export function getSkillGap() {
  return request(() => api.get('/roadmaps/current/skill-gap/'))
}
