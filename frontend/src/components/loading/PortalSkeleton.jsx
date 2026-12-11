import {
  Skeleton,
  SkeletonAvatar,
  SkeletonCard,
  SkeletonChart,
  SkeletonHeading,
  SkeletonProgress,
  SkeletonText,
} from '../common/Skeleton.jsx'

export default function PortalSkeleton({ page = 'portal' }) {
  const isAssessment = page === 'assessments'
  return (
    <main
      className="skeleton-screen skeleton-screen--portal"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="sr-only">Loading your student workspace.</span>
      <aside className="skeleton-sidebar" aria-hidden="true">
        <Skeleton className="skeleton-logo" />
        <div className="skeleton-nav-list">
          {Array.from({ length: 6 }, (_, index) => (
            <Skeleton key={index} className="skeleton-nav-item" />
          ))}
        </div>
      </aside>
      <div className="skeleton-portal-main">
        <header className="skeleton-topbar" aria-hidden="true">
          <Skeleton className="skeleton-topbar-title" />
          <SkeletonAvatar />
        </header>
        <div className="skeleton-portal-content">
          <div className="skeleton-page-heading" aria-hidden="true">
            <div>
              <SkeletonText />
              <SkeletonHeading />
              <SkeletonText className="skeleton-heading-description" />
            </div>
            <Skeleton className="skeleton-heading-action" />
          </div>
          <div className="skeleton-stats-row" aria-hidden="true">
            {Array.from({ length: 4 }, (_, index) => (
              <SkeletonCard key={index} className="skeleton-stat-card" />
            ))}
          </div>
          <div className="skeleton-content-grid" aria-hidden="true">
            {isAssessment ? (
              Array.from({ length: 4 }, (_, index) => (
                <SkeletonCard
                  key={index}
                  className="skeleton-assessment-card"
                />
              ))
            ) : (
              <>
                <SkeletonCard>
                  <SkeletonChart />
                </SkeletonCard>
                <SkeletonCard>
                  <SkeletonProgress />
                  <SkeletonText />
                  <SkeletonText />
                </SkeletonCard>
              </>
            )}
          </div>
        </div>
      </div>
    </main>
  )
}
