import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { registerHooks } from 'node:module'
import { test } from 'node:test'
import axios from 'axios'
import { transformWithOxc } from 'vite'

const providerUrl = new URL('./src/context/AuthContext.jsx', import.meta.url)
const reactFixture = 'data:text/javascript,' + encodeURIComponent(`
  export const {useCallback,useEffect,useMemo,useRef,useState} = globalThis.authTestHooks
`)
const provider = await transformWithOxc(
  (await readFile(providerUrl, 'utf8')).replace("from 'react'", `from '${reactFixture}'`),
  'AuthContext.jsx',
  { jsx: { runtime: 'automatic' } },
)
registerHooks({
  load(url, context, next) {
    if (url === providerUrl.href) return { format: 'module', shortCircuit: true, source: provider.code }
    const result = next(url, context)
    return url.endsWith('/apiClient.js')
      ? {
          ...result,
          source: result.source.toString().replaceAll(
            'import.meta.env',
            '({ VITE_API_BASE_URL: "/api/v1" })',
          ),
        }
      : result
  },
})

globalThis.window = { location: { origin: 'https://app.example.test' } }
let adapter
axios.defaults.adapter = async (config) => adapter(config)
let state
globalThis.authTestHooks = {
  useCallback: (callback) => callback,
  useEffect: () => {},
  useMemo: (callback) => callback(),
  useRef: (current) => ({ current }),
  useState: (initial) => {
    const index = state.push(initial) - 1
    return [initial, (value) => { state[index] = value }]
  },
}

const { AuthProvider } = await import('./src/context/AuthContext.jsx')
const { api, refreshAccessToken, toApiError } = await import('./src/api/apiClient.js')
const { getAccessToken } = await import('./src/utils/session.js')
const { getAuthErrorMessage } = await import('./src/utils/apiErrors.js')
const response = (data) => ({ data, status: 200 })
const turn = () => new Promise((resolve) => setImmediate(resolve))
const account = { id: 2 }

function deferred() {
  let resolve
  const promise = new Promise((done) => { resolve = done })
  return { promise, resolve }
}

function renderProvider() {
  state = []
  return AuthProvider({ children: null }).props.value
}

test('a fresh login waits for the restoring CSRF/refresh pair and fetches a fresh token', async () => {
  const bootstrap = deferred()
  const seen = []
  let cookie = null
  adapter = async (config) => {
    seen.push(config.url)
    if (config.url === '/auth/csrf/') {
      cookie = seen.length === 1 ? await bootstrap.promise : 'rotated-cookie'
      return response({ csrfToken: cookie })
    }
    assert.equal(config.headers.get('X-CSRFToken'), cookie)
    return config.url === '/auth/login/'
      ? response({ access: 'login-access', user: account })
      : response({ access: 'restore-access' })
  }
  const auth = renderProvider()
  const restore = auth.restoreSession()
  await turn()
  const login = auth.login({ email: 'user@example.test', password: 'fixture' })
  await turn()
  assert.deepEqual(seen, ['/auth/csrf/'])
  bootstrap.resolve('initial-cookie')
  await Promise.all([restore, login])
  assert.deepEqual(seen, ['/auth/csrf/', '/auth/token/refresh/', '/auth/csrf/', '/auth/login/'])
  assert.deepEqual(state.slice(0, 2), ['authenticated', account])
  assert.equal(getAccessToken(), 'login-access')
})

test('a delayed restoration cannot overwrite a completed login', async () => {
  const currentUser = deferred()
  const meStarted = deferred()
  adapter = (config) => {
    if (config.url === '/auth/me/') {
      meStarted.resolve()
      return currentUser.promise
    }
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fresh' })
    if (config.url === '/auth/token/refresh/') return response({ access: 'previous-access' })
    return response({ access: 'new-access', user: account })
  }
  const auth = renderProvider()
  const restore = auth.restoreSession()
  await meStarted.promise
  await auth.login({})
  currentUser.resolve(response({ user: { id: 1 } }))
  await restore
  assert.deepEqual(state.slice(0, 2), ['authenticated', account])
  assert.equal(getAccessToken(), 'new-access')
})

test('logout waits for an in-flight refresh cookie and leaves no access token', async () => {
  const refresh = deferred()
  const refreshStarted = deferred()
  const seen = []
  adapter = (config) => {
    seen.push(config.url)
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fresh' })
    if (config.url === '/auth/token/refresh/') {
      refreshStarted.resolve()
      return refresh.promise
    }
    assert.equal(config.headers.get('Authorization'), 'Bearer rotated-access')
    return response({ success: true })
  }
  const auth = renderProvider()
  const pendingRefresh = refreshAccessToken()
  await refreshStarted.promise
  const logout = auth.logout()
  await turn()
  assert.deepEqual(seen, ['/auth/csrf/', '/auth/token/refresh/'])
  refresh.resolve(response({ access: 'rotated-access' }))
  await Promise.all([pendingRefresh, logout])
  assert.equal(seen.at(-1), '/auth/logout/')
  assert.deepEqual(state.slice(0, 2), ['unauthenticated', null])
  assert.equal(getAccessToken(), null)
})

test('auth errors identify CSRF, permission, edge rejection, network and availability', () => {
  for (const [status, code, kind] of [
    [403, 'csrf_failed', 'csrf'],
    [403, 'permission_denied', 'permission'],
    [403, null, 'forbidden'],
    [503, null, 'unavailable'],
    [undefined, null, 'network'],
  ]) {
    const error = toApiError({
      response: status ? { status, headers: { 'x-auth-error': code, 'x-request-id': 'a'.repeat(32) } } : undefined,
    })
    assert.equal(error.kind, kind)
    if (status) assert.equal(error.requestId, 'a'.repeat(32))
    assert.ok(getAuthErrorMessage(error))
  }
})

test('a protected GET retries once after refresh, while a forbidden write is never replayed', async () => {
  const requests = []
  adapter = (config) => {
    requests.push(config.url)
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fresh' })
    if (config.url === '/auth/token/refresh/') return response({ access: 'renewed' })
    if (config.method === 'post') throw { config, response: { status: 403 } }
    if (!config._authRetry) throw { config, response: { status: 401 } }
    assert.equal(config.headers.get('Authorization'), 'Bearer renewed')
    return response({ success: true })
  }
  assert.equal((await api.get('/protected/')).data.success, true)
  await assert.rejects(api.post('/protected/', {}), (error) => error.status === 403)
  assert.deepEqual(requests, [
    '/protected/', '/auth/csrf/', '/auth/token/refresh/', '/protected/', '/protected/',
  ])
})

test('Vercel routes preserve API slashes, filesystem priority, and ATS isolation', async () => {
  const config = JSON.parse(await readFile(new URL('./vercel.json', import.meta.url), 'utf8'))
  assert.equal(config.rewrites, undefined)
  const [ats, api, filesystem, spa] = config.routes
  const auth = '/api/v1/auth/login/'
  assert.match(auth, new RegExp(api.src))
  assert.equal(auth.replace(new RegExp(api.src), api.dest),
    'https://maverick-career-api.onrender.com/api/v1/auth/login/')
  assert.doesNotMatch(auth, new RegExp(ats.src))
  assert.match('/ats-api/score-cv', new RegExp(ats.src))
  assert.equal('/ats-api/score-cv'.replace(new RegExp(ats.src), ats.dest),
    'https://ats-cv-maker-api.onrender.com/api/score-cv')
  const stripped = ats.transforms.map(({ type, op, target }) => [type, op, target.key])
  for (const header of ['cookie', 'authorization', 'x-csrftoken', 'x-csrf-token', 'x-xsrf-token']) {
    assert.ok(stripped.some(([type, op, key]) => type === 'request.headers' && op === 'delete' && key === header))
  }
  assert.ok(stripped.some(([type, op, key]) => type === 'response.headers' && op === 'delete' && key === 'set-cookie'))
  assert.equal(api.transforms, undefined)
  assert.equal(filesystem.handle, 'filesystem')
  assert.match('/dashboard/settings', new RegExp(spa.src))
  for (const pathname of [auth, '/ats-api/unknown', '/assets/index.js']) {
    assert.doesNotMatch(pathname, new RegExp(spa.src))
  }
})
