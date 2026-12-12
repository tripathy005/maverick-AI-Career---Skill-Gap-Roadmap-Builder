export async function registerAndSignIn(register, login, payload, onRegistered) {
  await register(payload)
  onRegistered()
  try {
    await login({ email: payload.email, password: payload.password })
    return true
  } catch {
    return false
  }
}
