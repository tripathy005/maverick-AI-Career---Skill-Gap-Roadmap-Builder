import { sections } from '../../features/studentProfile/fields.js'
import { Skeleton } from '../common/Skeleton.jsx'

export default function OnboardingSkeleton() {
  return (
    <main className="onboarding-page skeleton-screen--onboarding" role="status" aria-busy="true">
      <span className="sr-only">Loading student onboarding.</span>
      <div className="onboarding-shell" aria-hidden="true">
        <header className="onboarding-header">
          <Skeleton width="8rem" height="2.65rem" />
          <p className="grow"><Skeleton className="mx-auto" width="12rem" height="0.75rem" /></p>
          <Skeleton width="4rem" height="0.875rem" />
        </header>
        <div className="onboarding-progress">
          <div className="onboarding-progress-top gap-2">
            <Skeleton width="5rem" height="0.875rem" />
            <Skeleton width="6rem" height="0.875rem" />
          </div>
          <div className="stepper">
            {[...sections.map(({ title }) => title), 'Review'].map((title) => (
              <div key={title} className="stepper-item min-w-0">
                <Skeleton />
                <small className="relative z-1 min-w-0 grow"><Skeleton width="5rem" height="0.75rem" /></small>
              </div>
            ))}
          </div>
        </div>
        <div className="onboarding-card student-form">
          <Skeleton width="10rem" height="1.75rem" />
          <div className="student-fields">
            {sections[0].fields.map(({ name }) => (
              <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2" key={name}>
                <Skeleton width="8rem" height="0.75rem" />
                <Skeleton height="2.75rem" />
              </div>
            ))}
          </div>
          <div className="student-actions">
            <Skeleton width="7rem" height="2.75rem" />
          </div>
        </div>
      </div>
    </main>
  )
}
