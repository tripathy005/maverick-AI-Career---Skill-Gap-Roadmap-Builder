import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { registerHooks } from 'node:module'
import { test } from 'node:test'
import axios from 'axios'
import { transformWithOxc } from 'vite'

const providerUrl = new URL('./src/context/AuthContext.jsx', import.meta.url)
const forgotUrl = new URL('./src/pages/ForgotPassword.jsx', import.meta.url)
const reactFixture = 'data:text/javascript,' + encodeURIComponent(`
  export const {useCallback,useEffect,useMemo,useRef,useState} = globalThis.authTestHooks
`)
const provider = await transformWithOxc(
  (await readFile(providerUrl, 'utf8')).replace("from 'react'", `from '${reactFixture}'`),
  'AuthContext.jsx',
  { jsx: { runtime: 'automatic' } },
)
const uiFixture = 'data:text/javascript,export default function Fixture(){}'
const appUrl = new URL('./src/App.jsx', import.meta.url)
const guardUrl = new URL('./src/routes/ProtectedRoute.jsx', import.meta.url)
const authFixture = 'data:text/javascript,export const useAuth = () => globalThis.routeAuth'
const routeFixtures = new Map()
for (const url of [appUrl, guardUrl]) {
  const source = (await readFile(url, 'utf8'))
    .replace("from 'react'", `from '${reactFixture}'`)
    .replace(/from '\.{1,2}\/[^']+\.jsx'/g, `from '${uiFixture}'`)
    .replace(/from '\.{1,2}\/hooks\/useAuth\.js'/g, `from '${authFixture}'`)
    .replace("import './App.css'", '')
  const { code } = await transformWithOxc(source, url.pathname.split('/').at(-1), { jsx: { runtime: 'automatic' } })
  routeFixtures.set(url.href, code)
}
const forgotForm = await transformWithOxc(
  (await readFile(forgotUrl, 'utf8'))
    .replace("from 'react'", `from '${reactFixture}'`)
    .replace(/from '\.\.\/components\/auth\/[^']+'/g, `from '${uiFixture}'`),
  'ForgotPassword.jsx',
  { jsx: { runtime: 'automatic' } },
)
registerHooks({
  load(url, context, next) {
    if (routeFixtures.has(url)) return { format: 'module', shortCircuit: true, source: routeFixtures.get(url) }
    if (url === providerUrl.href) return { format: 'module', shortCircuit: true, source: provider.code }
    if (url === forgotUrl.href) return { format: 'module', shortCircuit: true, source: forgotForm.code }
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
let initialState = []
globalThis.authTestHooks = {
  useCallback: (callback) => callback,
  useEffect: () => {},
  useMemo: (callback) => callback(),
  useRef: (current) => ({ current }),
  useState: (initial) => {
    const index = state.push(initialState[state.length] ?? initial) - 1
    return [state[index], (value) => { state[index] = value }]
  },
}

const { AuthProvider } = await import('./src/context/AuthContext.jsx')
const { default: App } = await import('./src/App.jsx')
const { default: ProtectedRoute } = await import('./src/routes/ProtectedRoute.jsx')
const { default: ForgotPassword } = await import('./src/pages/ForgotPassword.jsx')
const { api, refreshAccessToken, toApiError } = await import('./src/api/apiClient.js')
const { clearAccessToken, getAccessToken, queueAuthRequest, setAccessToken } = await import('./src/utils/session.js')
const { getAuthErrorMessage, getRegistrationErrorMessage, parseRetryAfter } =
  await import('./src/utils/apiErrors.js')
const { forgotPassword, register } = await import('./src/api/authService.js')
const response = (data) => ({ data, status: 200 })
const turn = () => new Promise((resolve) => setImmediate(resolve))
const account = { id: 2 }

test('Retry-After accepts seconds and HTTP dates, and rejects invalid values', () => {
  const now = Date.UTC(2026, 11, 12, 10, 0, 0)
  assert.equal(parseRetryAfter('60', now), 60)
  assert.equal(parseRetryAfter(new Date(now + 12000).toUTCString(), now), 12)
  for (const value of [undefined, '', 'broken', '0', '-5', '1.5', '9999999999999999999']) {
    assert.equal(parseRetryAfter(value, now), null)
  }
  assert.equal(parseRetryAfter(new Date(now - 1000).toUTCString(), now), null)
})

test('recovery preserves the cooldown header without replaying its POST', async () => {
  const calls = []
  adapter = (config) => {
    calls.push(config.url)
    if (config.method === 'get') return response({ csrfToken: 'fixture' })
    throw { config, response: { status: 429, headers: { 'retry-after': '45' } } }
  }
  await assert.rejects(forgotPassword('user@example.test'), (error) => error.retryAfter === 45)
  assert.deepEqual(calls, ['/auth/csrf/', '/auth/forgot-password/'])
})

test('recovery form suppresses duplicate submissions and displays the server cooldown', async () => {
  const requestStarted = deferred()
  const releaseRequest = deferred()
  let posts = 0
  adapter = async (config) => {
    if (config.method === 'get') return response({ csrfToken: 'fixture' })
    posts += 1
    requestStarted.resolve()
    await releaseRequest.promise
    throw { config, response: { status: 429, headers: { 'retry-after': '45' } } }
  }
  state = []
  initialState = ['fixture@example.test']
  try {
    const submit = ForgotPassword().props.children.props.onSubmit
    const event = { preventDefault() {} }
    const first = submit(event)
    await requestStarted.promise
    await submit(event)
    releaseRequest.resolve()
    await first
    await submit(event)
    assert.equal(posts, 1)
    initialState = state
    state = []
    const button = ForgotPassword().props.children.props.children[2]
    assert.equal(button.props.disabled, true)
    assert.equal(button.props.children, 'Try again in 45s')
  } finally {
    initialState = []
  }
})

test('registration proceeds during an unresolved refresh and a timeout is not replayed', async () => {
  const pending = deferred()
  const started = deferred()
  let registrations = 0
  adapter = (config) => {
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fixture' })
    if (config.url === '/auth/token/refresh/') {
      started.resolve()
      return pending.promise
    }
    assert.equal(config.url, '/auth/register/')
    registrations += 1
    if (registrations === 1) return response({ success: true })
    throw { config, code: 'ECONNABORTED' }
  }
  const refresh = refreshAccessToken()
  await started.promise
  assert.deepEqual(await register({}), { success: true })
  await assert.rejects(register({}), (error) => {
    assert.match(getRegistrationErrorMessage(error), /may have completed/)
    return error.code === 'ECONNABORTED'
  })
  assert.equal(registrations, 2)
  pending.resolve(response({ access: 'refreshed' }))
  await refresh
})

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
  setAccessToken('expired-access')
  adapter = (config) => {
    seen.push(config.url)
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fresh' })
    if (config.url === '/auth/token/refresh/') {
      refreshStarted.resolve()
      return refresh.promise
    }
    if (config.headers.get('Authorization') === 'Bearer expired-access') {
      throw { config, response: { status: 401 } }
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
  assert.equal(seen.filter((url) => url === '/auth/token/refresh/').length, 1)
  assert.deepEqual(state.slice(0, 2), ['unauthenticated', null])
  assert.equal(getAccessToken(), null)
})

test('logout can invalidate a valid refresh cookie even with an expired access token', async () => {
  setAccessToken('expired')
  let logoutAttempts = 0
  adapter = (config) => {
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fixture' })
    if (config.url === '/auth/token/refresh/') return response({ access: 'new-access' })
    assert.equal(config.url, '/auth/logout/')
    logoutAttempts += 1
    if (config.headers.get('Authorization') === 'Bearer expired') {
      throw { config, response: { status: 401 } }
    }
    assert.equal(config.headers.get('Authorization'), 'Bearer new-access')
    return response({ success: true })
  }
  await renderProvider().logout()
  assert.equal(logoutAttempts, 2)
  assert.equal(getAccessToken(), null)
  assert.equal(state[0], 'unauthenticated')
})

test('root waits for startup and redirects authenticated users through the protected dashboard', () => {
  const RootRoute = App().props.children[0].props.element.type
  const originalPage = { deepLink: '/learning?topic=python#courses' }
  globalThis.routeAuth = { status: 'initializing' }
  assert.equal(RootRoute().props.to, undefined)
  assert.notEqual(ProtectedRoute({ children: originalPage }), originalPage)
  globalThis.routeAuth = { status: 'authenticated' }
  assert.deepEqual(RootRoute().props, { to: '/dashboard', replace: true })
  assert.equal(ProtectedRoute({ children: originalPage }), originalPage)
  globalThis.routeAuth = { status: 'unauthenticated' }
  assert.equal(RootRoute().props.to, undefined)
  assert.deepEqual(ProtectedRoute({ children: originalPage }).props, { to: '/login', replace: true })
})

test('new page instances restore from a rotating cookie and stay signed out after logout', async () => {
  let cookie = true
  let rotations = 0
  adapter = (config) => {
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fixture' })
    if (config.url === '/auth/token/refresh/') {
      if (!cookie) throw { config, response: { status: 401 } }
      return response({ access: `access-${++rotations}` })
    }
    if (config.url === '/auth/logout/') {
      cookie = false
      return response({ success: true })
    }
    assert.equal(config.url, '/auth/me/')
    assert.equal(config.headers.get('Authorization'), `Bearer access-${rotations}`)
    return response({ user: account })
  }
  for (const opening of ['reload', 'reopened tab', 'another tab']) {
    clearAccessToken()
    await renderProvider().restoreSession()
    assert.deepEqual(state.slice(0, 2), ['authenticated', account], opening)
  }
  await renderProvider().logout()
  await renderProvider().restoreSession()
  assert.deepEqual(state.slice(0, 2), ['unauthenticated', null])
  assert.equal(getAccessToken(), null)
  assert.equal(rotations, 3)
})

test('temporary restore errors keep the current route available for retry', async () => {
  adapter = (config) => { throw { config, response: { status: 503 } } }
  await renderProvider().restoreSession()
  assert.equal(state[0], 'unavailable')
  assert.equal(state[2].status, 503)
})

test('concurrent requests exchange an expired bearer once before sending a protected write', async () => {
  const payload = Buffer.from(JSON.stringify({ exp: 1 })).toString('base64url')
  setAccessToken(`fixture.${payload}.fixture`)
  const calls = []
  adapter = (config) => {
    calls.push(config.url)
    if (config.url === '/auth/csrf/') return response({ csrfToken: 'fixture' })
    if (config.url === '/auth/token/refresh/') return response({ access: 'replacement' })
    assert.equal(config.headers.get('Authorization'), 'Bearer replacement')
    return response({ success: true })
  }
  await Promise.all([api.get('/protected/'), api.post('/protected/', {})])
  assert.equal(calls.filter((url) => url === '/auth/token/refresh/').length, 1)
  assert.equal(calls.filter((url) => url === '/protected/').length, 2)
})

test('independent tab queues use the same browser lock for cookie changes', async () => {
  const { queueAuthRequest: otherTab } = await import('./src/utils/session.js?second-tab')
  const release = deferred()
  const started = deferred()
  const calls = []
  let lockTail = Promise.resolve()
  globalThis.navigator.locks = {
    request(name, request) {
      assert.equal(name, 'maverick-auth-session')
      const result = lockTail.then(request)
      lockTail = result.catch(() => {})
      return result
    },
  }
  try {
    const first = queueAuthRequest(async () => {
      calls.push('first')
      started.resolve()
      await release.promise
    })
    await started.promise
    const second = otherTab(() => calls.push('second'))
    await turn()
    assert.deepEqual(calls, ['first'])
    release.resolve()
    await Promise.all([first, second])
    assert.deepEqual(calls, ['first', 'second'])
  } finally {
    delete globalThis.navigator.locks
  }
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
  for (const header of ['cookie', 'authorization', 'x-backend-origin-secret', 'x-csrftoken', 'x-csrf-token', 'x-xsrf-token']) {
    assert.ok(stripped.some(([type, op, key]) => type === 'request.headers' && op === 'delete' && key === header))
  }
  assert.ok(stripped.some(([type, op, key]) => type === 'response.headers' && op === 'delete' && key === 'set-cookie'))
  assert.equal(filesystem.handle, 'filesystem')
  assert.match('/dashboard/settings', new RegExp(spa.src))
  for (const pathname of [auth, '/ats-api/unknown', '/assets/index.js']) {
    assert.doesNotMatch(pathname, new RegExp(spa.src))
  }
})
