import { useMemo, useRef, useState } from 'react'
import { CircleAlert, Search } from 'lucide-react'
import { skipToken, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import { JobCard, JobDetails, JobsEmpty, JobStatCard } from '../components/jobs/JobComponents.jsx'
import JobFilters from '../components/jobs/JobFilters.jsx'
import JobsSkeleton from '../components/loading/JobsSkeleton.jsx'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import { useAuth } from '../hooks/useAuth.js'
import { useJobFilters } from '../hooks/useJobFilters.js'
import { useJobs } from '../hooks/useJobs.js'
import './Jobs.css'

export default function Jobs() {
  const { user } = useAuth()
  return <JobsWorkspace key={user.id} userId={user.id} />
}

function JobsWorkspace({ userId }) {
  const { jobs, data, loading, searching, error, message, search, reload } = useJobs()
  const [openedJob, setOpenedJob] = useState(null)
  const opener = useRef(null)
  const searchRef = useRef(null)
  const queryClient = useQueryClient()
  // The jobs API has no bookmark endpoint. This account-scoped memory cache
  // is shared by the listing, the details dialog, and Saved Opportunities.
  const bookmarkKey = ['job-opportunities', 'session-bookmarks', userId]
  const { data: bookmarks } = useQuery({
    queryKey: bookmarkKey,
    queryFn: skipToken,
    initialData: () => new Map(),
    gcTime: Infinity,
  })
  const { jobsById, savedRecords } = useMemo(() => {
    const currentJobs = new Map(jobs.map((job) => [job.id, job]))
    return {
      jobsById: currentJobs,
      savedRecords: [...bookmarks.values()].map((job) => currentJobs.get(job.id) ?? job),
    }
  }, [jobs, bookmarks])
  const selected = openedJob && (jobsById.get(openedJob.id) ?? openedJob)
  const { filters, category, filteredJobs, updateFilter, applyFilters, setCategory, clearFilters } = useJobFilters(jobs, savedRecords)
  const savedTab = category === 'Saved Opportunities'

  function openDetails(job, button) {
    opener.current = button
    setOpenedJob(job)
  }

  function toggleSaved(job) {
    const current = queryClient.getQueryData(bookmarkKey)
    if (!current || job.id == null) return
    const next = new Map(current)
    const removed = next.delete(job.id)
    if (!removed) next.set(job.id, job)
    queryClient.setQueryData(bookmarkKey, next)
    toast.success(removed ? 'Removed from saved opportunities.' : 'Saved for this session.', {
      id: `job-bookmark-${job.id}`,
    })
  }

  const role = data?.job_role?.replaceAll('_', ' ')
  return (
    <StudentLayout title="Jobs & Internships">
      {loading && !data && !savedRecords.length ? <JobsSkeleton /> : (
        <div className="jobs-page">
          <header className="jobs-heading">
            <div>
              <h1>Jobs &amp; internships</h1>
              <p>{role ? `Explore openings for the ${role} role.` : 'Explore openings for your target role.'}</p>
            </div>
            <button type="button" className="button button--primary" onClick={search}
              disabled={searching} aria-busy={searching}>
              <Search aria-hidden="true" /> {searching ? 'Searching platforms…' : 'Search latest jobs'}
            </button>
          </header>
          {searching && <AuthStatusMessage>Checking platforms for new opportunities. You can keep browsing.</AuthStatusMessage>}
          {!searching && message && <AuthStatusMessage type={message.type}>{message.text}</AuthStatusMessage>}
          {error && (
            <div className="job-load-error" role="alert">
              <CircleAlert aria-hidden="true" />
              <p>{data ? 'Could not refresh opportunities. Your previous results are still available.' : 'Could not load opportunities.'}</p>
              <button type="button" className="button button--secondary button--small" onClick={reload}>Try again</button>
            </div>
          )}
          {data && (
            <dl className="job-stats-grid" aria-label="Opportunity statistics">
              <JobStatCard label="Available opportunities" value={data.count ?? jobs.length}
                detail={data.fresh_job_count != null ? `${data.fresh_job_count} fresh matches` : undefined} />
              <JobStatCard label="Full-time jobs" value={jobs.filter((job) => job.type === 'Full-time').length}
                detail="In these results" />
              <JobStatCard label="Internships" value={jobs.filter((job) => job.type === 'Internship').length}
                detail="In these results" />
              <JobStatCard label="Saved opportunities" value={bookmarks.size} detail="This session" />
            </dl>
          )}
          {(data || savedRecords.length > 0) && (
            <section className="portal-card job-section" aria-labelledby="job-section-title">
              <h2 id="job-section-title">Opportunities</h2>
              <JobFilters filters={filters} category={category} count={filteredJobs.length}
                records={[...jobs, ...savedRecords]} searchRef={searchRef}
                onUpdate={updateFilter} onApply={applyFilters} onCategory={setCategory} onClear={clearFilters} />
              <div id="job-results" aria-label={category} role="tabpanel" tabIndex={0}>
                {filteredJobs.length > 0 ? (
                  <div className="job-card-grid">
                    {filteredJobs.map((job) => (
                      <JobCard key={job.id} job={job} saved={bookmarks.has(job.id)}
                        onSave={toggleSaved} onDetails={openDetails} />
                    ))}
                  </div>
                ) : (!error || data || savedTab) && (
                  <JobsEmpty saved={savedTab && !savedRecords.length} noJobs={!savedTab && !jobs.length}
                    onClear={clearFilters} />
                )}
              </div>
            </section>
          )}
          {selected && (
            <JobDetails job={selected} saved={bookmarks.has(selected.id)} onClose={() => setOpenedJob(null)}
              onSave={toggleSaved} openerRef={opener} fallbackRef={searchRef} />
          )}
        </div>
      )}
    </StudentLayout>
  )
}
