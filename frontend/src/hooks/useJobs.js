import { useCallback, useEffect, useRef, useState } from 'react'
import { getJobSearchStatus, getJobs, requestJobSearch } from '../api/jobsApi.js'

const POLL_INTERVAL_MS = 3000
const MAX_POLLS = 40
const LABELS = {
  full_time: 'Full-time', internship: 'Internship', part_time: 'Part-time', contract: 'Contract',
  remote: 'Remote', hybrid: 'Hybrid', onsite: 'On-site', entry_level: 'Entry Level', experienced: 'Experienced',
}

function toRecord(job) {
  const location = job.location?.display || [job.location?.city, job.location?.state, job.location?.country].filter(Boolean).join(', ') || 'Location unavailable'
  const salary = job.salary?.text || (job.salary?.minimum || job.salary?.maximum ? `${job.salary.minimum || ''}${job.salary.minimum && job.salary.maximum ? ' – ' : ''}${job.salary.maximum || ''} ${job.salary.currency || ''}`.trim() : '')
  const skills = [...new Set([job.required_skills, job.preferred_skills].flat().filter(Boolean))]
  return { ...job, applicationUrl: job.application_url || job.canonical_url || job.source_url, type: LABELS[job.employment_type] || job.employment_type, arrangement: LABELS[job.work_mode] || job.work_mode, experience: LABELS[job.experience_level] || job.experience_level, domain: job.industry || '', location, skills, description: job.description || 'No description provided.', responsibilities: job.responsibilities || [], qualifications: job.qualifications || [], salary, posted: job.relative_posted || (job.posted_at ? new Date(job.posted_at).toLocaleDateString() : 'Recently collected'), match: job.matched_skills ? Math.round((job.matched_skills.length / Math.max(skills.length, 1)) * 100) : null, saved: false }
}

export function useJobs() {
  const [state, setState] = useState({ loading: true, searching: false, error: null, data: null })
  const timer = useRef(null)
  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: null }))
    try { const data = await getJobs(); setState({ loading: false, searching: false, error: null, data: { ...data, results: (data.results || []).map(toRecord) } }) }
    catch (error) { setState({ loading: false, searching: false, error, data: null }) }
  }, [])
  useEffect(() => { load(); return () => clearTimeout(timer.current) }, [load])
  const search = useCallback(async () => {
    setState((current) => ({ ...current, searching: true, error: null }))
    try {
      const started = await requestJobSearch()
      if (!started.request_id) { await load(); return }
      let polls = 0
      const poll = async () => {
        const status = await getJobSearchStatus(started.request_id)
        if (['completed', 'insufficient_results', 'failed'].includes(status.status) || polls >= MAX_POLLS) { await load(); return }
        polls += 1; timer.current = setTimeout(poll, POLL_INTERVAL_MS)
      }
      await poll()
    } catch (error) { setState((current) => ({ ...current, searching: false, error })) }
  }, [load])
  return { ...state, jobs: state.data?.results || [], search, reload: load }
}
