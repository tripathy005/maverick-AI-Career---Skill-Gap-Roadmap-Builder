import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  getCurrentUser,
  login as loginRequest,
  logout as logoutRequest,
  refreshAccessToken,
  register as registerRequest,
} from '../api/authService.js'
import { clearAccessToken } from '../utils/session.js'
import { AuthContext } from './authContext.js'

export function AuthProvider({ children }) {
  const [status, setStatus] = useState('initializing')
  const [user, setUser] = useState(null)
  const [error, setError] = useState(null)

  const restoreSession = useCallback(async () => {
    try {
      await refreshAccessToken()
      const currentUser = await getCurrentUser()
      setUser(currentUser)
      setStatus('authenticated')
    } catch (restoreError) {
      clearAccessToken()
      setUser(null)
      if (restoreError.status && restoreError.status !== 401) {
        setError(restoreError)
      }
      setStatus('unauthenticated')
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => restoreSession(), 0)
    return () => window.clearTimeout(timer)
  }, [restoreSession])

  const login = useCallback(async (payload) => {
    setStatus('authenticating')
    setError(null)
    try {
      const response = await loginRequest(payload)
      setUser(response.user)
      setStatus('authenticated')
      return response.user
    } catch (loginError) {
      setError(loginError)
      setStatus('unauthenticated')
      throw loginError
    }
  }, [])

  const register = useCallback(async (payload) => {
    setError(null)
    return registerRequest(payload)
  }, [])

  const logout = useCallback(async () => {
    setStatus('logging-out')
    setError(null)
    let logoutError = null
    try {
      await logoutRequest()
    } catch (caughtError) {
      setError(caughtError)
      logoutError = caughtError
    } finally {
      setUser(null)
      setStatus('unauthenticated')
    }
    if (logoutError) throw logoutError
  }, [])

  const value = useMemo(
    () => ({ status, user, error, login, register, logout, restoreSession }),
    [status, user, error, login, register, logout, restoreSession],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
