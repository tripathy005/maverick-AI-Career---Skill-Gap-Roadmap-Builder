import { api, toApiError } from './apiClient.js'

async function request(call) {
  try { return (await call()).data } catch (error) { throw toApiError(error) }
}

export function getJobs(params = {}) { return request(() => api.get('/jobs/recommendations/', { params })) }
export function getJob(jobId) { return request(() => api.get(`/jobs/${jobId}/`)) }
export function requestJobSearch() { return request(() => api.post('/jobs/search/', {})) }
export function getJobSearchStatus(requestId) { return request(() => api.get(`/jobs/search/${requestId}/`)) }
