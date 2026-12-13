import { useMemo, useState } from 'react'
import { BriefcaseBusiness, CheckCircle2, GraduationCap, HeartHandshake } from 'lucide-react'
import { skipToken, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import { ErrorState, PageHeader, SectionCard } from '../components/portal/DashboardComponents.jsx'
import JobsSkeleton from '../components/loading/JobsSkeleton.jsx'
import { JobCard, JobDetails, JobFilters, JobsEmpty, JobStatCard } from '../components/jobs/JobComponents.jsx'
import { useJobFilters } from '../hooks/useJobFilters.js'
import { useJobs } from '../hooks/useJobs.js'
import { useAuth } from '../hooks/useAuth.js'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'

export default function Jobs() {
  const { user } = useAuth()
  return <JobsWorkspace key={user.id} userId={user.id} />
}

function JobsWorkspace({ userId }) {
  const { jobs, data, loading, searching, error, message, search, reload } = useJobs()
  const [openedJob, setOpenedJob] = useState(null)
  const queryClient = useQueryClient()
  // The jobs API does not yet persist bookmarks. Keep them scoped to this
  // signed-in account in the same memory cache cleared on session changes.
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
  // Keep the open details available if a search changes the current results.
  // Bookmark state always comes from the account cache, even for this display fallback.
  const selected = openedJob && (jobsById.get(openedJob.id) ?? openedJob)
  const { filters, category, filteredJobs, activeFilterCount, updateFilter, setCategory, clearFilters } = useJobFilters(jobs, savedRecords)
  const stats = useMemo(() => ({
    available: jobs.length,
    fullTime: jobs.filter((job) => job.type === 'Full-time').length,
    internships: jobs.filter((job) => job.type === 'Internship').length,
    saved: bookmarks.size,
  }), [jobs, bookmarks.size])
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
  if (loading && !data) return <StudentLayout title="Jobs & Internships"><JobsSkeleton /></StudentLayout>
  if (error && !data) return <StudentLayout title="Jobs & Internships"><ErrorState onRetry={reload} /></StudentLayout>
  const role = data?.job_role?.replaceAll('_', ' ') || 'your target role'
  return (
    <StudentLayout title="Jobs & Internships">
      <div className="jobs-page">
        <PageHeader eyebrow="Student workspace" title="Jobs & Internships" description={`Live opportunities matched to ${role}.`} action={<button type="button" className="button button--primary" onClick={search} disabled={searching}>{searching ? 'Searching platforms…' : 'Search latest jobs'}</button>} />
        {searching && <div className="demo-banner" role="status" aria-live="polite"><span>Live search in progress</span> We are collecting the latest opportunities for your role. This can take up to a couple of minutes.</div>}
        {!searching && message && <AuthStatusMessage type={message.type === 'error' ? 'error' : message.type === 'success' ? 'success' : 'info'}>{message.text}</AuthStatusMessage>}
        <section className="job-stats-grid">
          <JobStatCard icon={BriefcaseBusiness} label="Available opportunities" value={stats.available} detail={data?.fresh_job_count ? `${data.fresh_job_count} fresh matches` : 'Role matches'} />
          <JobStatCard icon={CheckCircle2} label="Full-time jobs" value={stats.fullTime} detail="From your role" tone="orange" />
          <JobStatCard icon={GraduationCap} label="Internships" value={stats.internships} detail="From your role" />
          <JobStatCard icon={HeartHandshake} label="Saved opportunities" value={stats.saved} detail="Saved this session" tone="orange" />
        </section>
        <SectionCard title="Opportunities for you" eyebrow={role}>
          {jobs.length || savedRecords.length ? <>
            <JobFilters filters={filters} category={category} count={filteredJobs.length} activeFilterCount={activeFilterCount} onUpdate={updateFilter} onCategory={setCategory} onClear={clearFilters} />
            {filteredJobs.length ? <div className="job-card-grid">{filteredJobs.map((job) => (
              <JobCard key={job.id} job={job} saved={bookmarks.has(job.id)} onSave={toggleSaved} onDetails={setOpenedJob} />
            ))}</div> : <JobsEmpty saved={category === 'Saved Opportunities' && !bookmarks.size} onClear={clearFilters} />}
          </> : <JobsEmpty noJobs />}
        </SectionCard>
        {selected && (
          <JobDetails job={selected} saved={bookmarks.has(selected.id)} onClose={() => setOpenedJob(null)} onSave={toggleSaved} />
        )}
      </div>
    </StudentLayout>
  )
}
