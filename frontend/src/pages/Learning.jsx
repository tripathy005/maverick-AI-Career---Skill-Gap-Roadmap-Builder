import { useEffect, useMemo, useState } from 'react'
import { BookOpen, Bookmark, Clock3, PlayCircle, RotateCcw } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import {
  ContinueLearning,
  LearningEmptyState,
  LearningFilters,
  LearningResourceCard,
  LearningStatCard,
} from '../components/learning/LearningComponents.jsx'
import { getPreviewState } from '../mocks/previewStates.js'
import { useLearningFilters } from '../hooks/useLearningFilters.js'
import { useAuth } from '../hooks/useAuth.js'

function NeutralLearningState() {
  const navigate = useNavigate()
  return (
    <>
      <PageHeader
        eyebrow="Student workspace"
        title="Learning Hub"
        description="Discover learning resources aligned with your career goals and skill development journey."
      />
      <div className="learning-neutral-banner">
        <span>
          <BookOpen aria-hidden="true" />
        </span>
        <div>
          <h2>Your personalized learning hub is being prepared.</h2>
          <p>
            Learning recommendations will appear here when your career profile,
            assessment results and learning preferences are available. No
            fictional resources are being shown for this account.
          </p>
          <button
            type="button"
            className="button button--primary button--small"
            onClick={() => navigate('/onboarding')}
          >
            Review Student Onboarding
          </button>
        </div>
      </div>
      <div className="learning-stats-grid">
        <LearningStatCard
          icon={BookOpen}
          label="Completed resources"
          value="—"
          detail="Not available yet"
        />
        <LearningStatCard
          icon={PlayCircle}
          label="In progress"
          value="—"
          detail="Not available yet"
          tone="orange"
        />
        <LearningStatCard
          icon={Bookmark}
          label="Saved resources"
          value="—"
          detail="Not available yet"
        />
        <LearningStatCard
          icon={Clock3}
          label="Total learning time"
          value="—"
          detail="Not available yet"
          tone="orange"
        />
      </div>
    </>
  )
}

function LearningPreview({ data }) {
  const [resources, setResources] = useState(data.learningResources)
  const {
    filters,
    filteredResources,
    activeFilterCount,
    updateFilter,
    clearFilters,
  } = useLearningFilters(resources)
  const stats = useMemo(() => {
    const completed = resources.filter(
      (resource) => resource.status === 'Completed',
    )
    const inProgress = resources.filter(
      (resource) => resource.status === 'In Progress',
    )
    const saved = resources.filter((resource) => resource.saved)
    const minutes = completed
      .concat(inProgress)
      .reduce((total, resource) => total + resource.durationMinutes, 0)
    return {
      completed: completed.length,
      inProgress: inProgress.length,
      saved: saved.length,
      hours: Math.round((minutes / 60) * 10) / 10,
    }
  }, [resources])
  const continueResources = resources.filter(
    (resource) => resource.status === 'In Progress',
  )
  function toggleSaved(id) {
    setResources((current) =>
      current.map((resource) =>
        resource.id === id ? { ...resource, saved: !resource.saved } : resource,
      ),
    )
  }
  function updateProgress(id) {
    setResources((current) =>
      current.map((resource) => {
        if (resource.id !== id) return resource
        if (resource.status === 'Not Started')
          return { ...resource, status: 'In Progress', progress: 20 }
        if (resource.status === 'In Progress')
          return { ...resource, status: 'Completed', progress: 100 }
        return resource
      }),
    )
  }
  return (
    <>
      <PageHeader
        eyebrow="Development preview"
        title="Learn. Practice. Grow."
        description="Discover learning resources aligned with your career goals and skill development journey."
        action={
          <div className="learning-role-summary">
            <span>Example target role</span>
            <strong>{data.learningStudent.role}</strong>
          </div>
        }
      />
      <div className="demo-banner">
        <span>Development preview</span> Resources, progress and bookmarks are
        fictional records held in memory only. No AI recommendation API has been
        called.
      </div>
      <section className="learning-stats-grid">
        <LearningStatCard
          icon={BookOpen}
          label="Completed resources"
          value={stats.completed}
          detail="Illustrative records"
        />
        <LearningStatCard
          icon={PlayCircle}
          label="In progress"
          value={stats.inProgress}
          detail="Development preview"
          tone="orange"
        />
        <LearningStatCard
          icon={Bookmark}
          label="Saved resources"
          value={stats.saved}
          detail="In-memory only"
        />
        <LearningStatCard
          icon={Clock3}
          label="Total learning time"
          value={`${stats.hours} hr`}
          detail="From sample records"
          tone="orange"
        />
      </section>
      <SectionCard
        title="Continue learning"
        eyebrow="Pick up where you left off"
      >
        <ContinueLearning
          resources={continueResources}
          onProgress={updateProgress}
        />
      </SectionCard>
      <SectionCard
        title="Explore learning resources"
        eyebrow="Illustrative recommendations"
        action={
          <span className="card-note">
            {filteredResources.length} result
            {filteredResources.length === 1 ? '' : 's'}
          </span>
        }
      >
        <LearningFilters
          filters={filters}
          resources={resources}
          activeFilterCount={activeFilterCount}
          onUpdate={updateFilter}
          onClear={clearFilters}
        />
        {filteredResources.length ? (
          <div className="learning-resource-grid">
            {filteredResources.map((resource) => (
              <LearningResourceCard
                key={resource.id}
                resource={resource}
                onToggleSaved={toggleSaved}
                onProgress={updateProgress}
              />
            ))}
          </div>
        ) : (
          <div className="learning-no-results">
            <RotateCcw aria-hidden="true" />
            <h3>No matching resources</h3>
            <p>Try a broader search or clear one or more filters.</p>
            <button
              type="button"
              className="button button--secondary button--small"
              onClick={clearFilters}
            >
              Clear filters
            </button>
          </div>
        )}
      </SectionCard>
      <p className="learning-footer-note">
        Learning completion is separate from verified skill mastery. Future
        backend services will determine authoritative progress and
        recommendations.
      </p>
    </>
  )
}

export default function Learning() {
  const { user } = useAuth()
  const state = getPreviewState()
  const [data, setData] = useState(null)
  useEffect(() => {
    if (!import.meta.env.DEV || state !== 'existing') return undefined
    let active = true
    const demoModulePath = '/src/mocks/' + 'learning.js'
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
    content = <LoadingSkeleton />
  else if (state === 'error' || data?.error)
    content = <ErrorState onRetry={() => window.location.reload()} />
  else if (state === 'existing') content = <LearningPreview data={data} />
  else if (state === 'empty')
    content = (
      <SectionCard title="Learning Hub" eyebrow="Empty state">
        <LearningEmptyState
          onStart={() => window.location.assign('/onboarding')}
        />
      </SectionCard>
    )
  else content = <NeutralLearningState />
  return (
    <StudentLayout title="Learning Hub" student={identity} pageState={state}>
      <div className="learning-page">{content}</div>
    </StudentLayout>
  )
}
