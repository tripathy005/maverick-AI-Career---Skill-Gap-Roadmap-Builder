import { useCallback, useEffect, useRef, useState } from 'react'
import { useMutation, useMutationState, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import {
  getLibrary,
  getRecommendations,
  getResourceSearchStatus,
  requestResourceSearch,
  resourceActivity,
} from '../api/learningApi.js'
import { getSessionGeneration, isSessionChanging } from '../utils/session.js'

const POLL_INTERVAL_MS = 5000
const MAX_POLLS = 72
const ACTIVE = ['pending', 'running']
const PLATFORMS = {
  youtube: 'YouTube', udemy: 'Udemy', coursera: 'Coursera', edx: 'edX', freecodecamp: 'freeCodeCamp',
}
const STATUS = { not_started: 'Not Started', in_progress: 'In Progress', completed: 'Completed' }
const LIBRARY_LIMIT = 100

export const learningKeys = {
  recommendations: (userId) => ['learning', 'recommendations', userId],
  library: (userId) => ['learning', 'library', userId],
  activity: (userId, session) => ['learning', 'activity', userId, session],
}

function category(item) {
  if (item.type === 'course') return 'Courses'
  if (item.format === 'playlist') return 'Playlists'
  if (item.format === 'one_shot') return 'One-shot videos'
  return 'Videos'
}

function capitalized(value) {
  return value && value !== 'unknown' ? value.charAt(0).toUpperCase() + value.slice(1) : ''
}

// Backend resource -> the shape the Learning Hub components render. Unknown values become ''.
export function toResource(item) {
  return {
    id: item.id,
    title: item.title,
    description: item.description || '',
    url: item.url,
    category: category(item),
    skill: (item.matched_skills || [])[0] || '',
    skills: item.matched_skills || [],
    difficulty: capitalized(item.difficulty),
    cost: capitalized(item.pricing),
    provider: PLATFORMS[item.platform] || item.platform || '',
    saved: Boolean(item.saved),
    status: STATUS[item.progress_status] || 'Not Started',
  }
}

function patchItem(item, { resource_id, ...fields }) {
  return item.id === resource_id ? { ...item, ...fields } : item
}

function patchLibrary(data, item, state) {
  if (!data) return data
  const current = data.saved.find(({ id }) => id === item.id)
  const wasSaved = Boolean(current || (data.stats.saved > data.saved.length && item.saved))
  const saved = data.saved.filter(({ id }) => id !== item.id)
  if (state.saved) saved.unshift(patchItem(current || item, state))
  if (state.saved_at) {
    saved.sort((a, b) => Date.parse(b.saved_at || 0) - Date.parse(a.saved_at || 0))
  }
  return {
    ...data,
    saved: saved.slice(0, LIBRARY_LIMIT),
    in_progress: data.in_progress.map((row) => patchItem(row, state)),
    stats: { ...data.stats, saved: data.stats.saved + Number(state.saved) - Number(wasSaved) },
  }
}

export function useLearning(userId) {
  const queryClient = useQueryClient()
  const session = getSessionGeneration()
  const activityKey = learningKeys.activity(userId, session)
  const recommendationKey = learningKeys.recommendations(userId)
  const libraryKey = learningKeys.library(userId)
  const recommendations = useQuery({
    queryKey: recommendationKey,
    queryFn: ({ signal }) => getRecommendations(signal),
    enabled: Boolean(userId),
  })
  const library = useQuery({
    queryKey: libraryKey,
    queryFn: ({ signal }) => getLibrary(signal),
    enabled: Boolean(userId),
  })

  const pending = useMutationState({
    filters: { mutationKey: activityKey, exact: true, status: 'pending' },
    select: (mutation) => mutation.state.variables,
  })
  const { mutateAsync } = useMutation({
    mutationKey: activityKey,
    retry: false,
    mutationFn: async ({ item, action, optimistic }) => {
      const isCurrent = () => session === getSessionGeneration() && !isSessionChanging()
      if (!isCurrent()) return
      const readState = async () => {
        const latest = await getLibrary()
        if (!isCurrent()) return
        const saved = latest.saved.find(({ id }) => id === item.id)
        if (saved) return { resource_id: item.id, saved: true, saved_at: saved.saved_at }
        if (latest.stats.saved <= latest.saved.length) return { resource_id: item.id, saved: false, saved_at: null }
        // A resource outside the first 100 saved rows may still be saved.
        const entry = (await getRecommendations()).results.find(({ id }) => id === item.id)
        if (!entry) throw new Error('Saved status could not be confirmed')
        return { resource_id: item.id, saved: entry.saved, saved_at: entry.saved_at }
      }
      let state
      try {
        const response = await resourceActivity(item.id, action)
        if (response.resource_id !== item.id || typeof response.saved !== 'boolean') {
          throw new Error('Unexpected resource activity response')
        }
        const { resource_id, saved, progress_status, saved_at, started_at, completed_at } = response
        state = { resource_id, saved, progress_status, saved_at, started_at, completed_at }
      } catch (error) {
        if (!isCurrent()) return
        if (!optimistic) throw error
        if (!error.status || error.status === 408 || error.status >= 500) {
          try {
            state = await readState()
          } catch {
            if (!isCurrent()) return
            toast.warning('Saved status could not be checked. Please try again.')
            void queryClient.invalidateQueries({ queryKey: libraryKey, refetchType: 'none' })
            void queryClient.invalidateQueries({ queryKey: recommendationKey, refetchType: 'none' })
            return
          }
        }
        if (isCurrent() && (!state || state.saved !== (action === 'save'))) {
          toast.error(action === 'save' ? 'Could not save this resource. Try again.' : 'Could not remove this resource. Try again.')
        }
      }
      if (!state || !isCurrent()) return
      // Discard reads that began before this response. Patch only this resource
      // so a simultaneous mutation on another card retains its confirmed state.
      const hasRecommendations = Boolean(queryClient.getQueryData(recommendationKey))
      await Promise.all([
        hasRecommendations && queryClient.cancelQueries({ queryKey: recommendationKey }),
        queryClient.cancelQueries({ queryKey: libraryKey }),
      ])
      if (!isCurrent()) return
      const currentLibrary = queryClient.getQueryData(libraryKey)
      const currentItem = queryClient.getQueryData(recommendationKey)?.results.find(({ id }) => id === item.id) || item
      queryClient.setQueryData(recommendationKey, (data) =>
        data && { ...data, results: data.results.map((row) => patchItem(row, state)) },
      )
      if (optimistic && currentLibrary) {
        queryClient.setQueryData(libraryKey, (data) => patchLibrary(data, currentItem, state))
      }
      if (!hasRecommendations) {
        void queryClient.invalidateQueries({ queryKey: recommendationKey })
      }
      // Progress changes affect ordering and server-calculated weekly totals.
      // A truncated Saved list may also need a replacement row.
      if (!optimistic || !currentLibrary || (!state.saved && currentLibrary.stats.saved > currentLibrary.saved.length)) {
        await queryClient.invalidateQueries({ queryKey: libraryKey })
      }
    },
  })

  function act(resourceId, action) {
    if (isSessionChanging() || getSessionGeneration() !== session) return
    const ongoing = queryClient.getMutationCache().findAll({ mutationKey: activityKey, exact: true, status: 'pending' })
    if (ongoing.some(({ state }) => state.variables.item.id === resourceId)) return
    const item = [library.data?.saved, recommendations.data?.results, library.data?.in_progress]
      .map((rows) => rows?.find(({ id }) => id === resourceId))
      .find(Boolean)
    if (!item) return
    return mutateAsync({ item, action, optimistic: action === 'save' || action === 'unsave' })
  }

  // Derive all views from the same pending operations. A refetch can refresh
  // confirmed data while an outstanding bookmark still takes precedence.
  const pendingIds = new Set(pending.map(({ item }) => item.id))
  let visibleLibrary = library.data
  let visibleResults = recommendations.data?.results || []
  for (const { item, action, optimistic } of pending) {
    if (!optimistic) continue
    const state = { resource_id: item.id, saved: action === 'save' }
    const currentItem = visibleResults.find(({ id }) => id === item.id) || item
    visibleLibrary = patchLibrary(visibleLibrary, currentItem, state)
    visibleResults = visibleResults.map((row) => patchItem(row, state))
  }

  // "Find resources" for a role or skills that have nothing published yet.
  const [search, setSearch] = useState({ searching: false, message: null })
  const timer = useRef(null)
  const refresh = useCallback(async (status) => {
    await queryClient.invalidateQueries({ queryKey: learningKeys.recommendations(userId) })
    setSearch({
      searching: false,
      message: status === 'failed'
        ? { type: 'error', text: 'The resource search could not finish. Please try again later.' }
        : status === 'timeout'
          ? { type: 'info', text: 'Still searching in the background. Check back in a few minutes.' }
          : null,
    })
  }, [queryClient, userId])
  const poll = useCallback((requestId) => {
    let polls = 0
    const tick = async () => {
      try {
        const status = await getResourceSearchStatus(requestId)
        polls += 1
        if (ACTIVE.includes(status.status) && polls < MAX_POLLS) {
          timer.current = setTimeout(tick, POLL_INTERVAL_MS)
          return
        }
        await refresh(ACTIVE.includes(status.status) ? 'timeout' : status.status)
      } catch {
        setSearch({ searching: false, message: { type: 'error', text: 'The resource search could not finish. Please try again later.' } })
      }
    }
    clearTimeout(timer.current)
    timer.current = setTimeout(tick, POLL_INTERVAL_MS)
  }, [refresh])
  useEffect(() => () => clearTimeout(timer.current), [])

  const running = recommendations.data?.collection_status
  const runningId = running && ACTIVE.includes(running.status) ? running.request_id : null
  useEffect(() => {
    // A search started earlier is still running: keep following it.
    if (runningId) poll(runningId)
  }, [runningId, poll])

  const findResources = useCallback(async () => {
    setSearch({ searching: true, message: null })
    try {
      const started = await requestResourceSearch()
      if (started.request_id && ACTIVE.includes(started.status)) poll(started.request_id)
      else await refresh(started.status || 'completed')
    } catch (error) {
      setSearch({
        searching: false,
        message: {
          type: 'error',
          text: error.status === 429 ? 'You have reached today’s search limit. Please try again tomorrow.'
            : 'The resource search could not be started. Please try again.',
        },
      })
    }
  }, [poll, refresh])

  return {
    recommendations,
    library,
    resources: visibleResults.map(toResource),
    inProgress: (visibleLibrary?.in_progress || []).map(toResource),
    saved: (visibleLibrary?.saved || []).map(toResource),
    stats: visibleLibrary?.stats,
    pendingIds,
    act,
    findResources,
    searching: search.searching || Boolean(runningId),
    searchMessage: search.message,
  }
}
