import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createRoadmap,
  getCurrentRoadmap,
  getOnboardingStatus,
  getSkillGap,
} from '../api/roadmapApi.js'

// Keys include the signed-in user's id so cached data never crosses accounts.
export const roadmapKeys = {
  onboarding: (userId) => ['onboarding', 'status', userId],
  current: (userId) => ['roadmap', 'current', userId],
  skillGap: (userId) => ['roadmap', 'skill-gap', userId],
}

export function useOnboardingStatus(userId) {
  return useQuery({
    queryKey: roadmapKeys.onboarding(userId),
    queryFn: getOnboardingStatus,
    enabled: Boolean(userId),
    staleTime: 60000,
  })
}

// Resolves to null (not an error) when the student has not created a roadmap yet.
export function useCurrentRoadmap(userId, { enabled = true } = {}) {
  return useQuery({
    queryKey: roadmapKeys.current(userId),
    queryFn: async () => {
      try {
        return await getCurrentRoadmap()
      } catch (error) {
        if (error.errorCode === 'ROADMAP_NOT_FOUND') return null
        throw error
      }
    },
    enabled: Boolean(userId) && enabled,
  })
}

export function useSkillGap(userId, { enabled = true } = {}) {
  return useQuery({
    queryKey: roadmapKeys.skillGap(userId),
    queryFn: getSkillGap,
    enabled: Boolean(userId) && enabled,
  })
}

export function useCreateRoadmap(userId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createRoadmap,
    onSuccess: (roadmap) => {
      queryClient.setQueryData(roadmapKeys.current(userId), roadmap)
      queryClient.invalidateQueries({ queryKey: roadmapKeys.skillGap(userId) })
    },
  })
}
