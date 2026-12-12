import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  getCurrentUser,
  login as loginRequest,
  logout as logoutRequest,
  refreshAccessToken,
  register as registerRequest,
} from '../api/authService.js'
import { clearAccessToken, getSessionGeneration, isSessionChanging } from '../utils/session.js'
import { AuthContext } from './authContext.js'

export function AuthProvider({ children }) {
  const [status, setStatus] = useState('initializing')
  const [user, setUser] = useState(null)
  const [error, setError] = useState(null)
  const operation = useRef(0)

  const restoreSession = useCallback(async () => {
    if (isSessionChanging()) return
    const revision = ++operation.current
    const generation = getSessionGeneration()
    const isCurrent = () =>
      revision === operation.current && generation === getSessionGeneration()
    try {
      await refreshAccessToken()
      if (!isCurrent()) return
      const currentUser = await getCurrentUser()
      if (!isCurrent()) return
      setUser(currentUser)
      setStatus('authenticated')
    } catch (restoreError) {
      if (!isCurrent()) return
      clearAccessToken()
      setUser(null)
      if (restoreError.status && restoreError.status !== 401) {
        setError(restoreError)
      }
      setStatus('unauthenticated')
    }
  }, [])

  useEffect(() => {
    const revision = operation.current
    const timer = window.setTimeout(() => {
      if (revision === operation.current) restoreSession()
    }, 0)
    return () => {
      window.clearTimeout(timer)
      operation.current += 1
    }
  }, [restoreSession])

  const login = useCallback(async (payload) => {
    const revision = ++operation.current
    setStatus('authenticating')
    setError(null)
    try {
      const response = await loginRequest(payload)
      if (revision !== operation.current) throw new Error('The sign-in was superseded.')
      setUser(response.user)
      setStatus('authenticated')
      return response.user
    } catch (loginError) {
      if (revision === operation.current) {
        setError(loginError)
        setUser(null)
        setStatus('unauthenticated')
      }
      throw loginError
    }
  }, [])

  const register = useCallback(async (payload) => {
    setError(null)
    return registerRequest(payload)
  }, [])

  const logout = useCallback(async () => {
    const revision = ++operation.current
    setStatus('logging-out')
    setError(null)
    try {
      await logoutRequest()
    } catch (caughtError) {
      if (revision === operation.current) setError(caughtError)
      throw caughtError
    } finally {
      if (revision === operation.current) {
        setUser(null)
        setStatus('unauthenticated')
      }
    }
  }, [])

  const value = useMemo(
    () => ({ status, user, error, login, register, logout, restoreSession }),
    [status, user, error, login, register, logout, restoreSession],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
