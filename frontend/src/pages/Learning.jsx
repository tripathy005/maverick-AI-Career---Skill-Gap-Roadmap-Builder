import { useState } from 'react'
import { BookOpen, CircleAlert, Search } from 'lucide-react'
import { Skeleton } from '../components/common/Skeleton.jsx'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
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
import './Learning.css'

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
      <AuthStatusMessage>Finding videos and courses for your skills…</AuthStatusMessage>
    )
  }
  if (message) {
    return <AuthStatusMessage type={message.type === 'error' ? 'error' : 'info'}>{message.text}</AuthStatusMessage>
  }
  if (data?.status === 'available' || !data) return null
  return (
    <div className="learning-coverage">
      <p>Recommendations refresh daily.</p>
      {data.can_request_search && (
        <button type="button" className="button button--secondary button--small" onClick={onFind}>
          Find resources now
        </button>
      )}
    </div>
  )
}

function LearningPlaceholder({ kind, label, showToolbar }) {
  const count = kind === 'stats' ? 4 : kind === 'resources' ? 3 : 1
  const layout = { stats: 'learning-stats-grid', resources: 'learning-resource-grid', row: 'continue-learning-list' }[kind]

  return (
    <div role="status" aria-busy="true">
      <span className="sr-only">{label}</span>
      {showToolbar && (
        <div className="learning-toolbar" aria-hidden="true">
          <div className="learning-toolbar-top">
            <div className="learning-search"><Skeleton height="2.75rem" /></div>
            <div className="learning-filter-trigger"><Skeleton height="2.75rem" /></div>
            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-1.5">
              <Skeleton width="3.5rem" height="0.75rem" />
              <Skeleton height="2.75rem" />
            </div>
          </div>
          <div className="learning-filter-inline">
            {[0, 1, 2, 3, 4].map((index) => (
              <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-1.5" key={index}>
                <Skeleton width="4rem" height="0.75rem" />
                <Skeleton height="2.75rem" />
              </div>
            ))}
          </div>
          <Skeleton width="5rem" height="0.75rem" />
        </div>
      )}
      <div className={layout} aria-hidden="true">
        {Array.from({ length: count }, (_, index) => kind === 'stats' ? (
          <div key={index} className="learning-stat-card">
            <Skeleton width="85%" height="0.875rem" />
            <Skeleton width="2rem" height="1.5rem" />
            <Skeleton width="55%" height="0.75rem" />
          </div>
        ) : kind === 'row' ? (
          <div key={index} className="continue-learning-item">
            <Skeleton className="continue-icon" />
            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2">
              <Skeleton width="13rem" height="1rem" />
              <Skeleton width="8rem" height="0.75rem" />
            </div>
            <div className="continue-learning-actions">
              <Skeleton width="7rem" height="2.75rem" />
            </div>
          </div>
        ) : (
          <div key={index} className="learning-resource-card">
            <div className="resource-card-top">
              <Skeleton width="5rem" height="1.5rem" radius="999px" />
              <Skeleton className="shrink-0" width="2.75rem" height="2.75rem" />
            </div>
            <Skeleton width="92%" height="1.25rem" />
            <Skeleton width="80%" height="0.875rem" />
            <div className="resource-details">
              <Skeleton width="4rem" height="1.25rem" radius="999px" />
              <Skeleton width="5rem" height="1.25rem" radius="999px" />
            </div>
            <Skeleton width="5rem" height="0.75rem" />
            <div className="resource-actions"><Skeleton width="8rem" height="2.75rem" /></div>
          </div>
        ))}
      </div>
    </div>
  )
}

function LearningError({ title, onRetry }) {
  return (
    <div className="learning-error" role="alert">
      <CircleAlert aria-hidden="true" />
      <p>{title}</p>
      <button type="button" className="button button--secondary button--small" onClick={onRetry}>Retry</button>
    </div>
  )
}

function LearningHub({ userId }) {
  const role = useTargetRole()
  const {
    recommendations, library, resources, inProgress, saved, stats, act, pendingIds, findResources, searching, searchMessage,
  } = useLearning(userId)
  const [actionError, setActionError] = useState('')
  const { filters, filteredResources, activeFilterCount, updateFilter, applyFilters, clearFilters } = useLearningFilters(resources)

  async function onAction(resourceId, action) {
    setActionError('')
    try {
      await act(resourceId, action)
    } catch {
      setActionError('That change could not be saved. Please try again.')
    }
  }

  return (
    <div className="learning-hub">
      <PageHeader
        title="Study resources"
        description="Videos, playlists and courses chosen for your target role and skill level."
        action={role && (
          <div className="learning-role-summary">
            <span>Target role</span>
            <strong>{role}</strong>
          </div>
        )}
      />
      {actionError && <AuthStatusMessage type="error">{actionError}</AuthStatusMessage>}
      {library.isPending ? <LearningPlaceholder kind="stats" label="Loading learning statistics" /> : (
        <section className="learning-stats-grid" aria-label="Learning statistics">
          <LearningStatCard label="Completed resources" value={stats?.completed} detail="All time" />
          <LearningStatCard label="In progress" value={stats?.in_progress} detail="Started resources" />
          <LearningStatCard label="Saved resources" value={stats?.saved} detail="In your library" />
          <LearningStatCard label="Completed this week" value={stats?.completed_this_week} detail="Since Monday" />
        </section>
      )}
      <SectionCard title="Continue learning" className="learning-section">
        {library.isPending ? <LearningPlaceholder kind="row" label="Loading learning activity" />
          : library.isError && !library.data
            ? <LearningError title="Your learning activity could not be loaded." onRetry={() => library.refetch()} />
            : <ContinueLearning resources={inProgress} onAction={onAction} pendingIds={pendingIds} />}
      </SectionCard>
      <SectionCard title="Explore learning resources" className="learning-section learning-explore">
        <CoverageNotice
          data={recommendations.data}
          searching={searching}
          message={searchMessage}
          onFind={findResources}
        />
        {recommendations.isError && (
          <LearningError title="Recommendations could not be refreshed." onRetry={() => recommendations.refetch()} />
        )}
        {recommendations.data && <LearningFilters
          filters={filters}
          resources={resources}
          activeFilterCount={activeFilterCount}
          onUpdate={updateFilter}
          onApply={applyFilters}
          onClear={clearFilters}
          resultCount={filteredResources.length}
        />}
        {recommendations.isPending ? <LearningPlaceholder kind="resources" label="Loading recommendations" showToolbar={!recommendations.data} />
          : !recommendations.data ? null : filteredResources.length ? (
          <div className="learning-resource-grid">
            {filteredResources.map((resource) => (
              <LearningResourceCard key={resource.id} resource={resource} onAction={onAction} pending={pendingIds.has(resource.id)} />
            ))}
          </div>
        ) : (
          <div className="learning-no-results">
            {resources.length ? <Search aria-hidden="true" /> : <BookOpen aria-hidden="true" />}
            <h3>{resources.length ? 'No matching resources' : 'No resources yet'}</h3>
            {resources.length > 0 && (
              <>
                <p>Try a broader search or clear one or more filters.</p>
                <button type="button" className="button button--secondary button--small" onClick={clearFilters}>
                  Clear filters
                </button>
              </>
            )}
            {!resources.length && <p>Recommendations will appear here when resources are available for your role.</p>}
          </div>
        )}
      </SectionCard>
      <SectionCard
        title="Saved resources"
        className="learning-section"
        action={library.data && <span className="card-note">{saved.length} saved</span>}
      >
        {library.isPending ? <LearningPlaceholder kind="row" label="Loading saved resources" />
          : library.isError && !library.data
            ? <p className="learning-footer-note">Retry loading your library in Continue learning.</p>
            : <SavedResources resources={saved} onAction={onAction} pendingIds={pendingIds} />}
      </SectionCard>
      <p className="learning-footer-note">
        Completing a resource is separate from verified skill mastery. Assessments measure your skills.
      </p>
    </div>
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
        <LearningHub key={user?.id} userId={user?.id} />
      </div>
    </StudentLayout>
  )
}
