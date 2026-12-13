import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/apiClient.js'
import { getSessionGeneration } from '../utils/session.js'
import { useAuth } from './useAuth.js'

const endpoint = '/onboarding/profile/'

export function useStudentProfile() {
  const { status, user } = useAuth()
  return useQuery({
    queryKey: ['student-profile', user?.id],
    enabled: status === 'authenticated' && user?.id != null,
    staleTime: 30_000,
    queryFn: async ({ signal }) => {
      const { data } = await api.get(endpoint, { signal })
      if (data?.success !== true || typeof data.completed !== 'boolean' ||
          !('profile' in data) || (data.completed && !data.profile)) {
        throw new Error('The profile response was invalid.')
      }
      return data
    },
  })
}

export function useProfileOptions(enabled = true) {
  return useQuery({
    queryKey: ['student-profile-options'],
    enabled,
    staleTime: Infinity,
    queryFn: async ({ signal }) => {
      const { data } = await api.get('/onboarding/options/', { signal })
      if (data?.success !== true || !Array.isArray(data.options?.career_domains)) {
        throw new Error('The profile options response was invalid.')
      }
      return data.options
    },
  })
}

export function useSaveStudentProfile() {
  const { user } = useAuth()
  const client = useQueryClient()
  return async (values, exists) => {
    const key = ['student-profile', user.id]
    const generation = getSessionGeneration()
    const checkSession = () => {
      if (generation !== getSessionGeneration()) throw new Error('The session changed.')
    }
    await client.cancelQueries({ queryKey: key })
    checkSession()
    const { data } = exists ? await api.patch(endpoint, values) : await api.post(endpoint, values)
    checkSession()
    if (data?.success !== true || typeof data.completed !== 'boolean' || !data.profile) {
      throw new Error('The profile update could not be confirmed.')
    }
    await client.cancelQueries({ queryKey: key })
    checkSession()
    client.setQueryData(key, data)
    return data
  }
}
