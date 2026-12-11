import {
  Skeleton,
  SkeletonButton,
  SkeletonHeading,
  SkeletonText,
} from '../common/Skeleton.jsx'

export default function OnboardingSkeleton() {
  return (
    <main
      className="skeleton-screen skeleton-screen--onboarding"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="sr-only">Loading student onboarding.</span>
      <div className="skeleton-onboarding-shell" aria-hidden="true">
        <header className="skeleton-onboarding-header">
          <Skeleton className="skeleton-logo" />
          <SkeletonText />
          <SkeletonText />
        </header>
        <div className="skeleton-onboarding-progress">
          <SkeletonText />
          <div className="skeleton-stepper">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="skeleton-step" />
            ))}
          </div>
          <Skeleton className="skeleton-progress-line" />
        </div>
        <section className="skeleton-onboarding-card">
          <SkeletonHeading />
          <SkeletonText />
          <div className="skeleton-form-grid">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="skeleton-form-field" />
            ))}
          </div>
          <div className="skeleton-form-actions">
            <SkeletonButton />
            <SkeletonButton />
          </div>
        </section>
      </div>
    </main>
  )
}
