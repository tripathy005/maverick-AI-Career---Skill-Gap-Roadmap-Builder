import { api, toApiError } from './apiClient.js'

// Generation waits for the AI provider (up to ~90 s on the backend).
const GENERATE_TIMEOUT_MS = 120000

async function request(call) {
  try {
    const response = await call()
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

export function getAssessmentOverview(signal) {
  return request(() => api.get('/assessments/overview/', { signal }))
}

export function generateAssessment(signal) {
  return request(() =>
    api.post('/assessments/generate/', {}, { timeout: GENERATE_TIMEOUT_MS, signal }),
  )
}

export function getAssessment(assessmentId, signal) {
  return request(() => api.get(`/assessments/${assessmentId}/`, { signal }))
}

export function answerQuestion(assessmentId, questionId, selectedAnswer) {
  return request(() =>
    api.post(`/assessments/${assessmentId}/answer/`, {
      question_id: questionId,
      selected_answer: selectedAnswer,
    }),
  )
}

export function getAssessmentResult(assessmentId) {
  return request(() => api.get(`/assessments/${assessmentId}/result/`))
}
