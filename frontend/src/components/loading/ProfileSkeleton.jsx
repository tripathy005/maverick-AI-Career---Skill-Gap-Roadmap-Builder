import {
  Skeleton,
  SkeletonCard,
  SkeletonHeading,
  SkeletonText,
} from '../common/Skeleton.jsx'

export default function ProfileSkeleton() {
  return (
    <div
      className="profile-content-skeleton"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="sr-only">Loading your profile.</span>
      <div className="skeleton-page-heading" aria-hidden="true">
        <div>
          <SkeletonText />
          <SkeletonHeading />
          <SkeletonText className="skeleton-heading-description" />
        </div>
        <Skeleton className="skeleton-heading-action" />
      </div>
      <SkeletonCard className="profile-header-skeleton" />
      <div className="profile-skeleton-grid" aria-hidden="true">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    </div>
  )
}
