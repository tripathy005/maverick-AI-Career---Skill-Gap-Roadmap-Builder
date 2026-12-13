import { useQuery, useQueryClient } from '@tanstack/react-query'
import { getAssessmentOverview } from '../api/assessmentApi.js'
import { roadmapKeys } from './useRoadmap.js'

export const assessmentKeys = {
  overview: (userId) => ['assessments', 'overview', userId],
}

export function useAssessmentOverview(userId) {
  return useQuery({
    queryKey: assessmentKeys.overview(userId),
    queryFn: ({ signal }) => getAssessmentOverview(signal),
    enabled: Boolean(userId),
  })
}

// After an assessment starts or finishes, refresh everything that depends on it,
// including the dashboard's roadmap progress and skill gaps.
export function useRefreshAssessmentData(userId) {
  const queryClient = useQueryClient()
  return ({ includeOverview = true } = {}) => {
    if (includeOverview) queryClient.invalidateQueries({ queryKey: assessmentKeys.overview(userId) })
    queryClient.invalidateQueries({ queryKey: roadmapKeys.current(userId) })
    queryClient.invalidateQueries({ queryKey: roadmapKeys.skillGap(userId) })
  }
}
