import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import {
  getCurrentUser,
  login as loginRequest,
  logout as logoutRequest,
  refreshAccessToken,
  register as registerRequest,
} from '../api/authService.js'
import { queryClient } from '../services/queryClient.js'
import {
  clearAccessToken,
  expireSession,
  getSessionGeneration,
  isSessionChanging,
  subscribeToSessionChanges,
} from '../utils/session.js'
import { AuthContext } from './authContext.js'

export function AuthProvider({ children }) {
  const [status, setStatus] = useState('initializing')
  const [user, setUser] = useState(null)
  const [error, setError] = useState(null)
  const operation = useRef(0)

  const restoreSession = useCallback(async () => {
    if (isSessionChanging()) return
    const revision = ++operation.current
    setStatus('initializing')
    setError(null)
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
      setError(restoreError.status === 401 ? null : restoreError)
      setStatus(restoreError.status === 401 ? 'unauthenticated' : 'unavailable')
    }
  }, [])

  useEffect(() => {
    const unsubscribe = subscribeToSessionChanges(
      () => {
        operation.current += 1
        queryClient.clear()
        setUser(null)
        setError(null)
        setStatus('unauthenticated')
      },
      (event) => {
        if (event.data !== 'session-changed' || isSessionChanging()) return
        expireSession()
        restoreSession()
      },
    )
    const revision = operation.current
    const timer = window.setTimeout(() => {
      if (revision === operation.current) restoreSession()
    }, 0)
    return () => {
      window.clearTimeout(timer)
      unsubscribe()
      operation.current += 1
    }
  }, [restoreSession])

  const login = useCallback(async (payload) => {
    const revision = ++operation.current
    setStatus('authenticating')
    setError(null)
    queryClient.clear()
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
      if (revision === operation.current) toast.success('Signed out.', { id: 'sign-out' })
    } catch (caughtError) {
      if (revision === operation.current) {
        setError(caughtError)
        toast.warning('Server sign-out could not be confirmed.', { id: 'sign-out' })
      }
      throw caughtError
    } finally {
      if (revision === operation.current) {
        queryClient.clear()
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
