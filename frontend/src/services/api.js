import axios from 'axios'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  timeout: 10000,
  headers: { Accept: 'application/json' },
  responseType: 'json',
  transitional: { silentJSONParsing: false },
})

api.interceptors.response.use(undefined, (error) => {
  const status = error.response?.status
  const message = error.response
    ? 'The API request failed.'
    : 'The API could not be reached.'
  return Promise.reject(Object.assign(new Error(message), { status }))
})
