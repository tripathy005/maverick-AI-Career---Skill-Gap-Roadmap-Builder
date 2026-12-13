import { useState } from 'react'
import { BookOpen, Bookmark, CalendarCheck, PlayCircle, RotateCcw } from 'lucide-react'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import {
  ContinueLearning,
  LearningFilters,
  LearningResourceCard,
  LearningStatCard,
  SavedResources,
} from '../components/learning/LearningComponents.jsx'
import AuthStatusMessage from '../components/auth/AuthStatusMessage.jsx'
import { useLearningFilters } from '../hooks/useLearningFilters.js'
import { useLearning } from '../hooks/useLearning.js'
import { useProfileOptions, useStudentProfile } from '../hooks/useStudentProfile.js'
import { useAuth } from '../hooks/useAuth.js'

function useTargetRole() {
  const profile = useStudentProfile().data?.profile
  const options = useProfileOptions(Boolean(profile)).data
  return options?.career_domains
    .find(({ value }) => value === profile?.career_domain)
    ?.roles.find(({ value }) => value === profile?.target_job_role)?.label
}

function CoverageNotice({ data, searching, message, onFind }) {
  if (searching) {
    return (
      <div className="demo-banner" role="status" aria-live="polite">
        <span>Finding resources</span> We are collecting videos and courses for your skills.
        This can take a couple of minutes.
      </div>
    )
  }
  if (message) {
    return <AuthStatusMessage type={message.type === 'error' ? 'error' : 'info'}>{message.text}</AuthStatusMessage>
  }
  if (data?.status === 'available' || !data) return null
  return (
    <div className="demo-banner">
      <span>More resources coming</span> Your recommendations are refreshed every morning.
      {data.can_request_search && (
        <>
          {' '}
          <button type="button" className="button button--secondary button--small" onClick={onFind}>
            Find resources now
          </button>
        </>
      )}
    </div>
  )
}

function LearningHub({ userId }) {
  const role = useTargetRole()
  const {
    recommendations, library, resources, inProgress, saved, stats, act, findResources, searching, searchMessage,
  } = useLearning(userId)
  const [actionError, setActionError] = useState('')
  const { filters, filteredResources, activeFilterCount, updateFilter, clearFilters } = useLearningFilters(resources)

  async function onAction(resourceId, action) {
    setActionError('')
    try {
      await act(resourceId, action)
    } catch {
      setActionError('That change could not be saved. Please try again.')
    }
  }

  if (recommendations.isPending || library.isPending) return <LoadingSkeleton />
  if (recommendations.isError || library.isError) {
    return (
      <ErrorState
        onRetry={() => {
          recommendations.refetch()
          library.refetch()
        }}
      />
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="Learning Hub"
        title="Learn. Practice. Grow."
        description="Videos, playlists and courses chosen for your target role and skill level."
        action={
          <div className="learning-role-summary">
            <span>Target role</span>
            <strong>{role || 'Your target role'}</strong>
          </div>
        }
      />
      {actionError && <AuthStatusMessage type="error">{actionError}</AuthStatusMessage>}
      <section className="learning-stats-grid">
        <LearningStatCard icon={BookOpen} label="Completed resources" value={stats?.completed ?? 0} detail="All time" />
        <LearningStatCard
          icon={PlayCircle}
          label="In progress"
          value={stats?.in_progress ?? 0}
          detail="Started, not completed"
          tone="orange"
        />
        <LearningStatCard icon={Bookmark} label="Saved resources" value={stats?.saved ?? 0} detail="Kept until you remove them" />
        <LearningStatCard
          icon={CalendarCheck}
          label="Completed this week"
          value={stats?.completed_this_week ?? 0}
          detail="Since Monday"
          tone="orange"
        />
      </section>
      <SectionCard title="Continue learning" eyebrow="Pick up where you left off">
        <ContinueLearning resources={inProgress} onAction={onAction} />
      </SectionCard>
      <SectionCard
        title="Explore learning resources"
        eyebrow="Recommended for your role"
        action={
          <span className="card-note">
            {filteredResources.length} result{filteredResources.length === 1 ? '' : 's'}
          </span>
        }
      >
        <CoverageNotice
          data={recommendations.data}
          searching={searching}
          message={searchMessage}
          onFind={findResources}
        />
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
              <LearningResourceCard key={resource.id} resource={resource} onAction={onAction} />
            ))}
          </div>
        ) : (
          <div className="learning-no-results">
            <RotateCcw aria-hidden="true" />
            <h3>{resources.length ? 'No matching resources' : 'No resources yet'}</h3>
            {resources.length > 0 && (
              <>
                <p>Try a broader search or clear one or more filters.</p>
                <button type="button" className="button button--secondary button--small" onClick={clearFilters}>
                  Clear filters
                </button>
              </>
            )}
          </div>
        )}
      </SectionCard>
      <SectionCard
        title="Saved resources"
        eyebrow="Your wishlist"
        action={<span className="card-note">{saved.length} saved</span>}
      >
        <SavedResources resources={saved} onAction={onAction} />
      </SectionCard>
      <p className="learning-footer-note">
        Completing a resource is separate from verified skill mastery. Assessments measure your skills.
      </p>
    </>
  )
}

export default function Learning() {
  const { user } = useAuth()
  const identity = {
    name: user?.full_name || 'Student',
    initials: (user?.full_name || 'Student')
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase(),
  }
  return (
    <StudentLayout title="Learning Hub" student={identity}>
      <div className="learning-page">
        <LearningHub userId={user?.id} />
      </div>
    </StudentLayout>
  )
}
