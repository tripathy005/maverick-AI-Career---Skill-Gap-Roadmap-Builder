import {
  Skeleton,
  SkeletonCard,
  SkeletonHeading,
  SkeletonText,
} from '../common/Skeleton.jsx'

export default function AssessmentSkeleton() {
  return (
    <div
      className="assessment-content-skeleton"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="sr-only">Loading assessments.</span>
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
      <div className="assessment-card-grid" aria-hidden="true">
        {Array.from({ length: 4 }, (_, index) => (
          <SkeletonCard key={index} className="skeleton-assessment-card" />
        ))}
      </div>
    </div>
  )
}
