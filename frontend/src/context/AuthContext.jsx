import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import {
  login as loginRequest,
  logout as logoutRequest,
  register as registerRequest,
  restoreAuthSession,
  verifyRegistration as verifyRegistrationRequest,
} from '../api/authService.js'
import { queryClient } from '../services/queryClient.js'
import {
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
  const pendingRestore = useRef(null)
  const verifiedAccount = useRef(null)

  const restoreSession = useCallback(() => {
    if (isSessionChanging()) return
    const generation = getSessionGeneration()
    if (pendingRestore.current?.generation === generation &&
        pendingRestore.current.revision === operation.current) {
      return pendingRestore.current.promise
    }
    const revision = ++operation.current
    setStatus('initializing')
    setError(null)
    const isCurrent = () =>
      revision === operation.current && generation === getSessionGeneration()
    const promise = restoreAuthSession(isCurrent)
      .then((currentUser) => {
        if (!isCurrent()) return
        if (verifiedAccount.current !== null && verifiedAccount.current !== currentUser.id) queryClient.clear()
        verifiedAccount.current = currentUser.id
        setUser(currentUser)
        setStatus('authenticated')
      })
      .catch((restoreError) => {
        if (!isCurrent()) return
        if (restoreError.status === 401 && ['refresh', 'identity'].includes(restoreError.authStage)) {
          expireSession()
          return
        }
        // Retain the access token and account cache for a safe verification retry.
        // Protected routes still require the authenticated status.
        setError(restoreError)
        setStatus('unavailable')
      })
      .finally(() => {
        if (pendingRestore.current?.promise === promise) pendingRestore.current = null
      })
    pendingRestore.current = { generation, revision, promise }
    return promise
  }, [])

  useEffect(() => {
    const unsubscribe = subscribeToSessionChanges(
      () => {
        operation.current += 1
        verifiedAccount.current = null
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

  const signIn = useCallback(async (submit, payload) => {
    const revision = ++operation.current
    setStatus('authenticating')
    setError(null)
    queryClient.clear()
    try {
      const response = await submit(payload)
      if (revision !== operation.current) throw new Error('The sign-in was superseded.')
      verifiedAccount.current = response.user.id
      setUser(response.user)
      setStatus('authenticated')
      return response.user
    } catch (loginError) {
      if (revision === operation.current) {
        verifiedAccount.current = null
        setError(loginError)
        setUser(null)
        setStatus('unauthenticated')
      }
      throw loginError
    }
  }, [])

  const login = useCallback((payload) => signIn(loginRequest, payload), [signIn])
  const verifyRegistration = useCallback((payload) => signIn(verifyRegistrationRequest, payload), [signIn])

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
        verifiedAccount.current = null
        queryClient.clear()
        setUser(null)
        setStatus('unauthenticated')
      }
    }
  }, [])

  const value = useMemo(
    () => ({ status, user, error, login, register, verifyRegistration, logout, restoreSession }),
    [status, user, error, login, register, verifyRegistration, logout, restoreSession],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
