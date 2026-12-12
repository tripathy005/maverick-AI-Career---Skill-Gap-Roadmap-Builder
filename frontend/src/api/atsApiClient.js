import axios from 'axios'

const configuredBase = import.meta.env?.VITE_ATS_API_BASE_URL?.trim() || '/ats-api'

export const atsApi = axios.create({
  baseURL: '/ats-api',
  timeout: 120000,
  withCredentials: false,
  withXSRFToken: false,
  adapter: 'fetch',
  headers: { Accept: 'application/json' },
})

// Axios merges global defaults. Explicitly remove anything configured by other clients.
atsApi.interceptors.request.use((config) => {
  if (configuredBase !== '/ats-api') {
    throw new Error('Set VITE_ATS_API_BASE_URL to /ats-api and rebuild the frontend.')
  }
  config.baseURL = '/ats-api'
  config.adapter = 'fetch'
  config.withCredentials = false
  config.withXSRFToken = false
  config.xsrfCookieName = null
  config.xsrfHeaderName = null
  config.auth = undefined
  config.headers.delete('Authorization')
  config.headers.delete('X-CSRFToken')
  config.headers.delete('X-CSRF-Token')
  config.headers.delete('Cookie')
  config.headers.delete('X-XSRF-TOKEN')
  // Axios otherwise defaults POST to urlencoded in non-browser runtimes.
  // Its Fetch adapter removes this unbounded type and lets Fetch add the boundary.
  if (config.data instanceof FormData)
    config.headers.set('Content-Type', 'multipart/form-data')
  return config
})
