import { useMemo, useState, useEffect } from 'react'
import {
  BriefcaseBusiness,
  CheckCircle2,
  GraduationCap,
  HeartHandshake,
  MapPin,
} from 'lucide-react'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  ErrorState,
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import JobsSkeleton from '../components/loading/JobsSkeleton.jsx'
import {
  JobCard,
  JobDetails,
  JobFilters,
  JobsEmpty,
  JobStatCard,
} from '../components/jobs/JobComponents.jsx'
import { useJobFilters } from '../hooks/useJobFilters.js'
import { getPreviewState } from '../mocks/previewStates.js'
import { useAuth } from '../hooks/useAuth.js'

function NeutralJobsState() {
  return (
    <>
      <PageHeader
        eyebrow="Student workspace"
        title="Jobs & Internships"
        description="Discover jobs and internships aligned with your skills, interests and career goals."
      />
      <div className="jobs-neutral-banner">
        <span>
          <BriefcaseBusiness aria-hidden="true" />
        </span>
        <div>
          <h2>Live opportunities are not available yet.</h2>
          <p>
            Job listings, recommendations, skill matching and saved
            opportunities will appear here after the backend job services are
            connected. General job exploration will remain available to every
            authenticated student.
          </p>
        </div>
      </div>
      <section className="job-stats-grid">
        <JobStatCard
          icon={BriefcaseBusiness}
          label="Available opportunities"
          value="—"
          detail="Not available yet"
        />
        <JobStatCard
          icon={CheckCircle2}
          label="Full-time jobs"
          value="—"
          detail="Not available yet"
          tone="orange"
        />
        <JobStatCard
          icon={GraduationCap}
          label="Internships"
          value="—"
          detail="Not available yet"
        />
        <JobStatCard
          icon={HeartHandshake}
          label="Saved opportunities"
          value="—"
          detail="Not available yet"
          tone="orange"
        />
      </section>
      <SectionCard
        title="Prepare for your next opportunity"
        eyebrow="What will be available"
      >
        <div className="job-guidance-grid">
          <article>
            <MapPin aria-hidden="true" />
            <h3>Explore broadly</h3>
            <p>
              Search by role, skill, location and work arrangement when live
              records become available.
            </p>
          </article>
          <article>
            <CheckCircle2 aria-hidden="true" />
            <h3>Understand your fit</h3>
            <p>
              Future backend data may show skill comparisons without treating
              unknown skills as missing.
            </p>
          </article>
          <article>
            <GraduationCap aria-hidden="true" />
            <h3>Keep learning</h3>
            <p>
              Use the Learning Hub and Assessments to build skills independently
              of job access.
            </p>
          </article>
        </div>
      </SectionCard>
    </>
  )
}

function JobsPreview({ data }) {
  const [records, setRecords] = useState(data.jobRecords)
  const [selected, setSelected] = useState(null)
  const {
    filters,
    category,
    filteredJobs,
    activeFilterCount,
    updateFilter,
    setCategory,
    clearFilters,
  } = useJobFilters(records)
  const stats = useMemo(
    () => ({
      available: records.length,
      fullTime: records.filter((job) => job.type === 'Full-time').length,
      internships: records.filter((job) => job.type === 'Internship').length,
      saved: records.filter((job) => job.saved).length,
    }),
    [records],
  )
  function toggleSaved(id) {
    setRecords((current) =>
      current.map((job) =>
        job.id === id ? { ...job, saved: !job.saved } : job,
      ),
    )
  }
  return (
    <>
      <PageHeader
        eyebrow="Development preview"
        title="Your next career opportunity starts here."
        description="Discover jobs and internships aligned with your skills, interests and career goals."
        action={
          <div className="learning-role-summary">
            <span>Example target role</span>
            <strong>{data.jobsStudent.role}</strong>
          </div>
        }
      />
      <div className="demo-banner">
        <span>Development preview</span> Listings, recommendations, match
        information and bookmarks are fictional records held in memory only. No
        job provider or recommendation API has been called.
      </div>
      <section className="job-stats-grid">
        <JobStatCard
          icon={BriefcaseBusiness}
          label="Available opportunities"
          value={stats.available}
          detail="Illustrative records"
        />
        <JobStatCard
          icon={CheckCircle2}
          label="Full-time jobs"
          value={stats.fullTime}
          detail="Development preview"
          tone="orange"
        />
        <JobStatCard
          icon={GraduationCap}
          label="Internships"
          value={stats.internships}
          detail="Development preview"
        />
        <JobStatCard
          icon={HeartHandshake}
          label="Saved opportunities"
          value={stats.saved}
          detail="In-memory only"
          tone="orange"
        />
      </section>
      <SectionCard
        title="Find your next opportunity"
        eyebrow="Explore the fictional catalogue"
      >
        <JobFilters
          filters={filters}
          category={category}
          count={filteredJobs.length}
          activeFilterCount={activeFilterCount}
          onUpdate={updateFilter}
          onCategory={setCategory}
          onClear={clearFilters}
        />
        {filteredJobs.length ? (
          <div className="job-card-grid">
            {filteredJobs.map((job) => (
              <JobCard
                key={job.id}
                job={job}
                onSave={toggleSaved}
                onDetails={setSelected}
              />
            ))}
          </div>
        ) : (
          <JobsEmpty
            saved={category === 'Saved Opportunities'}
            onClear={clearFilters}
          />
        )}
      </SectionCard>
      <p className="job-footer-note">
        Skill matches are illustrative comparisons, not hiring probabilities.
        Unknown student data is not treated as a missing skill.
      </p>
      {selected && (
        <JobDetails
          job={selected}
          onClose={() => setSelected(null)}
          onSave={(id) => {
            toggleSaved(id)
            setSelected((current) =>
              current ? { ...current, saved: !current.saved } : current,
            )
          }}
        />
      )}
    </>
  )
}

export default function Jobs() {
  const { user } = useAuth()
  const state = getPreviewState()
  const [data, setData] = useState(null)
  useEffect(() => {
    if (!import.meta.env.DEV || state !== 'existing') return undefined
    let active = true
    const demoModulePath = '/src/mocks/' + 'jobs.js'
    import(/* @vite-ignore */ demoModulePath)
      .then((module) => {
        if (active) setData(module)
      })
      .catch(() => {
        if (active) setData({ error: true })
      })
    return () => {
      active = false
    }
  }, [state])
  const identity = {
    name: user?.full_name || 'Student',
    initials: (user?.full_name || 'Student')
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase(),
  }
  let content
  if (state === 'loading' || (state === 'existing' && !data))
    content = <JobsSkeleton />
  else if (state === 'error' || data?.error)
    content = <ErrorState onRetry={() => window.location.reload()} />
  else if (state === 'empty')
    content = (
      <SectionCard title="Jobs & Internships" eyebrow="Empty state">
        <JobsEmpty saved onClear={() => {}} />
      </SectionCard>
    )
  else if (state === 'existing') content = <JobsPreview data={data} />
  else content = <NeutralJobsState />
  return (
    <StudentLayout
      title="Jobs & Internships"
      student={identity}
      pageState={state}
    >
      <div className="jobs-page">{content}</div>
    </StudentLayout>
  )
}
