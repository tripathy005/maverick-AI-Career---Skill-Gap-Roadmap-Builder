import {
  Skeleton,
  SkeletonCard,
  SkeletonHeading,
  SkeletonText,
} from '../common/Skeleton.jsx'

export default function JobsSkeleton() {
  return (
    <div
      className="jobs-content-skeleton"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="sr-only">Loading jobs and internships.</span>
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
      <SkeletonCard className="jobs-filter-skeleton" />
      <div className="job-card-grid" aria-hidden="true">
        {Array.from({ length: 6 }, (_, index) => (
          <SkeletonCard key={index} className="skeleton-job-card" />
        ))}
      </div>
    </div>
  )
}
