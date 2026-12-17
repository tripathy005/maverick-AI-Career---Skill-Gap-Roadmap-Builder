import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { createServer } from 'node:http'
import { tmpdir } from 'node:os'
import { extname, join, resolve } from 'node:path'
import { env } from 'node:process'
import test from 'node:test'
import { setTimeout as delay } from 'node:timers/promises'

async function until(check, description) {
  for (let attempt = 0; attempt < 120; attempt += 1) {
    const value = await check()
    if (value) return value
    await delay(50)
  }
  assert.fail(description)
}

async function chromium(t) {
  assert.ok(env.CHROME_PATH, 'Set CHROME_PATH to the installed Chromium executable.')
  const profile = await mkdtemp(join(tmpdir(), 'maverick-otp-browser-'))
  const child = spawn(env.CHROME_PATH, [
    '--headless', '--disable-background-networking', '--no-first-run',
    '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank',
  ], { windowsHide: true, stdio: 'ignore' })
  t.after(async () => {
    if (child.exitCode === null && child.pid) {
      const exited = once(child, 'exit')
      child.kill()
      await exited
    }
    if (resolve(profile).startsWith(resolve(tmpdir(), 'maverick-otp-browser-'))) {
      await rm(profile, { recursive: true, force: true, maxRetries: 8, retryDelay: 200 })
    }
  })
  const port = await until(async () => (
    await readFile(join(profile, 'DevToolsActivePort'), 'utf8').catch(() => '')
  ).split('\n')[0], 'Chromium did not start.')
  const pages = await fetch('http://127.0.0.1:' + port + '/json/list').then((r) => r.json())
  const socket = new WebSocket(pages.find((page) => page.type === 'page').webSocketDebuggerUrl)
  await Promise.race([once(socket, 'open'), once(socket, 'error').then(() => assert.fail('Chromium socket failed.'))])
  t.after(() => socket.close())
  let nextId = 0
  const callbacks = new Map()
  socket.addEventListener('message', ({ data }) => {
    const message = JSON.parse(data)
    callbacks.get(message.id)?.(message)
    callbacks.delete(message.id)
  })
  return (method, params) => new Promise((accept, reject) => {
    const id = ++nextId
    callbacks.set(id, ({ result, error }) => error ? reject(new Error(error.message)) : accept(result))
    socket.send(JSON.stringify({ id, method, params }))
  })
}

test('an eight-character password works in reset and registration with OTP', { timeout: 30_000 }, async (t) => {
  const build = resolve(env.OTP_FRONTEND_BUILD || 'dist')
  const calls = { start: 0, verify: 0, resend: 0, reset: 0 }
  const password = 'Q7!kZ8m#'
  const challenge = { success: true, challenge_id: '7d00264a-b330-46d9-823b-74ae2dbe6117', resend_after: 3 }
  const user = { id: 1, full_name: 'Test Learner', email: 'learner@example.test' }
  const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' }
  const server = createServer(async (request, response) => {
    const path = new URL(request.url, 'http://localhost').pathname
    const json = (status, body) => response.writeHead(status, { 'Content-Type': 'application/json' }).end(JSON.stringify(body))
    const error = (status, error_code, message) => json(status, { success: false, error_code, message })
    try {
      if (!path.startsWith('/api/v1/')) {
        const appPage = ['/signup', '/reset-password'].includes(path)
        if (!appPage && !/^\/assets\/[\w.-]+$/.test(path)) return response.writeHead(404).end()
        const file = appPage ? 'index.html' : path.slice(1)
        const content = await readFile(join(build, file))
        return response.writeHead(200, { 'Content-Type': mime[extname(file)] || 'application/octet-stream' }).end(content)
      }
      const parts = []
      for await (const chunk of request) parts.push(chunk)
      const body = parts.length ? JSON.parse(Buffer.concat(parts)) : {}
      if (request.method === 'POST') assert.equal(request.headers['x-csrftoken'], 'test-csrf')
      switch (path) {
        case '/api/v1/auth/csrf/': return json(200, { csrfToken: 'test-csrf' })
        case '/api/v1/auth/token/refresh/': return json(401, { success: false })
        case '/api/v1/auth/register/':
          assert.equal(body.email, user.email)
          assert.equal(body.password, password)
          if (++calls.start === 1) return error(503, 'OTP_DELIVERY_FAILED', 'Could not deliver the verification code.')
          return json(202, challenge)
        case '/api/v1/auth/reset-password/':
          assert.equal(body.password, password)
          assert.equal(body.confirm_password, password)
          calls.reset += 1
          return json(200, { success: true, message: 'Password reset successful.' })
        case '/api/v1/auth/register/verify/':
          assert.equal(body.challenge_id, challenge.challenge_id)
          await delay(400)
          if (++calls.verify === 1) {
            assert.equal(body.code, '123456')
            return error(400, 'OTP_INVALID', 'That verification code is incorrect.')
          }
          if (calls.verify === 2) return error(400, 'OTP_EXPIRED', 'This code has expired.')
          assert.equal(body.code, '082346')
          return json(200, { success: true, access: 'synthetic-access', user })
        case '/api/v1/auth/register/resend/':
          assert.equal(body.challenge_id, challenge.challenge_id)
          calls.resend += 1
          await delay(400)
          return json(202, challenge)
        case '/api/v1/onboarding/profile/':
          assert.equal(request.headers.authorization, 'Bearer synthetic-access')
          return json(200, { success: true, completed: false, profile: null })
        case '/api/v1/onboarding/options/': return json(200, { success: true, options: { career_domains: [] } })
        default: return json(404, {})
      }
    } catch (failure) {
      t.diagnostic(failure.message)
      if (!response.headersSent) response.writeHead(500)
      response.end()
    }
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  t.after(() => server.close())
  const send = await chromium(t)
  async function evaluate(expression) {
    const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, returnByValue: true })
    assert.ok(!exceptionDetails, exceptionDetails?.exception?.description)
    return result.value
  }
  const content = (text) => evaluate('document.body.innerText.includes(' + JSON.stringify(text) + ')')
  const button = (label) => '[...document.querySelectorAll("button")].find(b => b.textContent.trim() === ' + JSON.stringify(label) + ')'
  const click = (label) => evaluate(button(label) + '.click()')
  const waitText = (text) => until(() => content(text), 'Missing page text: ' + text)
  const input = (id, value) => evaluate(
    '((input, value) => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(input, value);' +
    ' input.dispatchEvent(new Event("input", { bubbles: true })); })' +
    '(' + 'document.getElementById(' + JSON.stringify(id) + '), ' + JSON.stringify(value) + ')',
  )
  const paste = (value) => evaluate(
    '(() => {const clipboardData = new DataTransfer(); clipboardData.setData("text", ' + JSON.stringify(value) +
    '); document.getElementById("registration-code").dispatchEvent(new ClipboardEvent("paste", { clipboardData, bubbles: true, cancelable: true }));})()',
  )
  async function fillPasswords() {
    await input('signup-password', password)
    await input('signup-confirm', password)
  }

  await send('Emulation.setDeviceMetricsOverride', { width: 320, height: 700, deviceScaleFactor: 1, mobile: true })
  const appUrl = 'http://127.0.0.1:' + server.address().port
  await send('Page.navigate', { url: appUrl + '/reset-password?uid=MQ&token=synthetic-token' })
  await waitText('At least 8 characters')
  await input('reset-password', password.slice(0, -1))
  await input('reset-confirm', password.slice(0, -1))
  await click('Reset Password')
  await waitText('Use at least 8 characters')
  await input('reset-password', password)
  await until(
    () => evaluate('document.querySelectorAll(".password-requirements .is-valid").length === 5'),
    'All five password requirements should pass.',
  )
  await click('Reset Password')
  await waitText('Passwords must match.')
  assert.equal(calls.reset, 0)
  await input('reset-confirm', password)
  await click('Reset Password')
  await waitText('Password reset successful.')

  await send('Page.navigate', { url: appUrl + '/signup' })
  await waitText('Send verification code')
  await input('signup-name', user.full_name)
  await input('signup-email', user.email)
  await fillPasswords()
  await click('Send verification code')
  await waitText('Could not deliver the verification code.')
  assert.equal(await evaluate('document.querySelector("#signup-password").value === ""'), true)
  await fillPasswords()
  await click('Send verification code')
  await waitText('Verify your email')
  assert.equal(await content('l•••@example.test'), true)
  assert.equal(await content('Resend code in'), true)
  assert.equal(await evaluate('document.activeElement.id === "registration-code"'), true)
  assert.equal(await evaluate('document.documentElement.scrollWidth === innerWidth && innerWidth === 320'), true)
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false })
  assert.equal(await evaluate('document.documentElement.scrollWidth === innerWidth'), true)

  await click('Change email address')
  await waitText('Send verification code')
  assert.equal(await evaluate('document.activeElement.id === "signup-email"'), true)
  await fillPasswords()
  await click('Send verification code')
  await waitText('Verify your email')
  await paste('123 456')
  await click('Verify Email')
  await until(() => evaluate('document.querySelector("#registration-code").disabled'), 'Verify did not disable input.')
  await waitText('That verification code is incorrect.')
  await click('Verify Email')
  await waitText('This code has expired.')
  await until(() => evaluate(button('Resend code') + '?.disabled === false'), 'Resend stayed disabled.')
  await click('Resend code')
  await waitText('Sending…')
  await waitText('A new verification code was sent.')
  await paste('082346')
  await click('Verify Email')
  await until(() => evaluate('location.pathname === "/onboarding"'), 'Verification did not navigate to onboarding.')
  await waitText('Education')
  assert.deepEqual(calls, { start: 3, verify: 3, resend: 1, reset: 1 })
})
