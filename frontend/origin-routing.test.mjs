import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'

const { routes } = JSON.parse(readFileSync(new URL('./vercel.json', import.meta.url)))
const secretHeader = 'x-backend-origin-secret'

test('the API rewrite overwrites a client header with server-side configuration', () => {
  const api = routes.find(({ src }) => src && new RegExp(src).test('/api/v1/auth/me/'))
  assert.deepEqual(api.transforms, [
    {
      type: 'request.headers',
      op: 'set',
      target: { key: secretHeader },
      args: '${BACKEND_ORIGIN_SECRET}',
      env: ['BACKEND_ORIGIN_SECRET'],
    },
    {
      type: 'response.headers',
      op: 'delete',
      target: { key: secretHeader },
    },
  ])
})

test('the credential-bearing route stays on the pinned origin and API path', () => {
  const authenticatedRoutes = routes.filter(({ transforms }) =>
    transforms?.some(({ type, op, target }) =>
      type === 'request.headers' && op === 'set' && target.key === secretHeader,
    ),
  )
  assert.equal(authenticatedRoutes.length, 1)
  const [{ src, dest }] = authenticatedRoutes
  const route = new RegExp(src)
  assert.equal(dest, 'https://maverick-career-api.onrender.com/api/v1/$1')
  for (const path of ['/api/v1/auth/me/', '/api/v1/jobs/', '/api/v1/health/']) {
    assert.equal(path.replace(route, dest), 'https://maverick-career-api.onrender.com' + path)
  }
  for (const path of ['/ats-api/score-cv', '/admin/', '/api/v1/../admin/', '/api/v1/%2e%2e/admin/']) {
    assert.equal(route.test(path), false)
  }
})
