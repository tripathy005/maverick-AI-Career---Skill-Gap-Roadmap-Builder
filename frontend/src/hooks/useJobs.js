import { useCallback, useEffect, useRef, useState } from 'react'
import { getJobSearchStatus, getJobs, requestJobSearch } from '../api/jobsApi.js'

// The backend scraper usually finishes in about 30-90 s; allow up to ~6 minutes before giving up polling.
const POLL_INTERVAL_MS = 5000
const MAX_POLLS = 72
const ACTIVE = ['pending', 'running']
const LABELS = {
  full_time: 'Full-time', internship: 'Internship', part_time: 'Part-time', contract: 'Contract',
  remote: 'Remote', hybrid: 'Hybrid', onsite: 'On-site', entry_level: 'Entry Level', experienced: 'Experienced',
}

const SHORT_DESCRIPTION_LENGTH = 160
const MAX_SKILLS = 15

// "unknown" (or missing) values are never shown to students.
function label(value) {
  if (!value || value === 'unknown') return ''
  return LABELS[value] || value
}

function shortDescription(description) {
  const flat = (description || '').replace(/•/g, '').replace(/\s+/g, ' ').trim()
  if (flat.length <= SHORT_DESCRIPTION_LENGTH) return flat
  return `${flat.slice(0, SHORT_DESCRIPTION_LENGTH).replace(/\s+\S*$/, '')}…`
}

function toRecord(job) {
  const location = job.location?.display || [job.location?.city, job.location?.state, job.location?.country].filter(Boolean).join(', ') || 'Location unavailable'
  const salary = job.salary?.text || (job.salary?.minimum || job.salary?.maximum ? `${job.salary.minimum || ''}${job.salary.minimum && job.salary.maximum ? ' – ' : ''}${job.salary.maximum || ''} ${job.salary.currency || ''}`.trim() : '')
  const skills = [...new Set([job.required_skills, job.preferred_skills].flat().filter(Boolean))].slice(0, MAX_SKILLS)
  return {
    ...job,
    applicationUrl: job.application_url || job.canonical_url || job.source_url,
    sourceUrl: job.source_url || job.canonical_url || '',
    source: job.source_name || '',
    logo: job.company_logo_url || '',
    type: label(job.employment_type),
    arrangement: label(job.work_mode),
    experience: label(job.experience_level),
    domain: job.industry || '',
    location,
    skills,
    description: job.description || 'No description provided.',
    summary: shortDescription(job.description),
    responsibilities: job.responsibilities || [],
    qualifications: job.qualifications || [],
    salary,
    posted: job.relative_posted || (job.posted_at ? new Date(job.posted_at).toLocaleDateString() : 'Recently collected'),
    match: job.matched_skills ? Math.round((job.matched_skills.length / Math.max(skills.length, 1)) * 100) : null,
    saved: false,
  }
}

function outcomeMessage(status, data) {
  const count = data?.results?.length || 0
  if (status === 'completed') {
    return { type: 'success', text: `Search complete. ${count} opportunit${count === 1 ? 'y' : 'ies'} available for your role.` }
  }
  if (status === 'insufficient_results') {
    return { type: 'info', text: `Search complete, but only ${count} matching opportunit${count === 1 ? 'y was' : 'ies were'} found right now. Try again later for new postings.` }
  }
  if (status === 'failed') {
    return { type: 'error', text: 'The job search could not finish. Please try again in a few minutes.' }
  }
  return { type: 'info', text: 'The search is still running in the background. Check back in a few minutes.' }
}

function searchError(error) {
  if (error?.status === 429) return { type: 'error', text: 'You have reached today’s job search limit. Please try again tomorrow.' }
  if (error?.status === 409) return { type: 'error', text: 'Complete or update your onboarding profile, then search again.' }
  return { type: 'error', text: 'The job search could not be started. Please try again.' }
}

export function useJobs() {
  const [state, setState] = useState({ loading: true, searching: false, error: null, data: null, message: null })
  const timer = useRef(null)
  const active = useRef(true)

  const fetchJobs = useCallback(async () => {
    const data = await getJobs()
    return { ...data, results: (data.results || []).map(toRecord) }
  }, [])

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: null }))
    try {
      const data = await fetchJobs()
      if (active.current) setState((current) => ({ ...current, loading: false, error: null, data }))
      return data
    } catch (error) {
      if (active.current) setState((current) => ({ ...current, loading: false, error, data: null }))
      return null
    }
  }, [fetchJobs])

  const finish = useCallback(async (status) => {
    const data = await load()
    if (active.current) setState((current) => ({ ...current, searching: false, message: outcomeMessage(status, data) }))
  }, [load])

  const poll = useCallback((requestId, polls = 0) => {
    clearTimeout(timer.current)
    timer.current = setTimeout(async () => {
      if (!active.current) return
      try {
        const status = await getJobSearchStatus(requestId)
        if (ACTIVE.includes(status.status) && polls + 1 < MAX_POLLS) {
          poll(requestId, polls + 1)
          return
        }
        await finish(ACTIVE.includes(status.status) ? 'timeout' : status.status)
      } catch {
        if (active.current) setState((current) => ({ ...current, searching: false, message: outcomeMessage('failed') }))
      }
    }, POLL_INTERVAL_MS)
  }, [finish])

  useEffect(() => {
    active.current = true
    load().then((data) => {
      // A search started earlier (another tab or a reload) is still running: keep following it.
      const running = data?.collection_status
      if (running && ACTIVE.includes(running.status) && active.current) {
        setState((current) => ({ ...current, searching: true, message: null }))
        poll(running.request_id)
      }
    })
    return () => {
      active.current = false
      clearTimeout(timer.current)
    }
  }, [load, poll])

  const search = useCallback(async () => {
    setState((current) => ({ ...current, searching: true, error: null, message: null }))
    try {
      const started = await requestJobSearch()
      if (!started.request_id) {
        // The backend already has enough fresh jobs for this role and returned them directly.
        await finish('completed')
        return
      }
      if (ACTIVE.includes(started.status)) poll(started.request_id)
      else await finish(started.status)
    } catch (error) {
      if (active.current) setState((current) => ({ ...current, searching: false, message: searchError(error) }))
    }
  }, [finish, poll])

  return { ...state, jobs: state.data?.results || [], search, reload: load }
}
