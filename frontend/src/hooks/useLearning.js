import { useCallback, useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  getLibrary,
  getRecommendations,
  getResourceSearchStatus,
  requestResourceSearch,
  resourceActivity,
} from '../api/learningApi.js'

const POLL_INTERVAL_MS = 5000
const MAX_POLLS = 72
const ACTIVE = ['pending', 'running']
const PLATFORMS = {
  youtube: 'YouTube', udemy: 'Udemy', coursera: 'Coursera', edx: 'edX', freecodecamp: 'freeCodeCamp',
}
const STATUS = { not_started: 'Not Started', in_progress: 'In Progress', completed: 'Completed' }

export const learningKeys = {
  recommendations: (userId) => ['learning', 'recommendations', userId],
  library: (userId) => ['learning', 'library', userId],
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

function patchItem(item, state) {
  return item.id === state.resource_id
    ? { ...item, saved: state.saved, progress_status: state.progress_status }
    : item
}

export function useLearning(userId) {
  const queryClient = useQueryClient()
  const recommendations = useQuery({
    queryKey: learningKeys.recommendations(userId),
    queryFn: getRecommendations,
    enabled: Boolean(userId),
  })
  const library = useQuery({
    queryKey: learningKeys.library(userId),
    queryFn: getLibrary,
    enabled: Boolean(userId),
  })

  // Save / unsave / start / complete. The recommendation item is updated in place and the
  // library (Continue learning, Saved, counts) is reloaded.
  const act = useCallback(async (resourceId, action) => {
    const state = await resourceActivity(resourceId, action)
    queryClient.setQueryData(learningKeys.recommendations(userId), (data) =>
      data ? { ...data, results: data.results.map((item) => patchItem(item, state)) } : data,
    )
    await queryClient.invalidateQueries({ queryKey: learningKeys.library(userId) })
    return state
  }, [queryClient, userId])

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
    resources: (recommendations.data?.results || []).map(toResource),
    inProgress: (library.data?.in_progress || []).map(toResource),
    saved: (library.data?.saved || []).map(toResource),
    stats: library.data?.stats,
    act,
    findResources,
    searching: search.searching || Boolean(runningId),
    searchMessage: search.message,
  }
}
