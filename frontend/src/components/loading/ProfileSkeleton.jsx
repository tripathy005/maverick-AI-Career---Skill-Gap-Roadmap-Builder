import { profileSections } from '../../features/studentProfile/fields.js'
import { Skeleton } from '../common/Skeleton.jsx'

export default function ProfileSkeleton() {
  return (
    <div role="status" aria-busy="true">
      <span className="sr-only">Loading your profile.</span>
      <div className="student-profile" aria-hidden="true">
        <div className="student-panel student-overview">
          <div className="student-overview-person">
            <Skeleton className="student-avatar student-avatar--overview" />
            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2">
              <Skeleton width="14rem" height="1.75rem" />
              <Skeleton width="11rem" height="0.875rem" />
              <Skeleton width="9rem" height="0.75rem" />
            </div>
          </div>
          <div className="student-overview-target grid-cols-[minmax(0,1fr)]">
            <Skeleton width="4.5rem" height="0.75rem" />
            <Skeleton width="9rem" height="1.125rem" />
          </div>
        </div>
        {profileSections.map(({ title, fields }, index) => (
          <div className={`student-panel${index < 2 ? ' student-panel--paired' : ''}`} key={title}>
            <div className="student-panel-heading">
              <Skeleton width="8rem" height="1.125rem" />
              <Skeleton width="4rem" height="2rem" />
            </div>
            <div className="student-summary student-summary--detailed">
              {fields.map(({ name }) => (
                <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2" key={name}>
                  <Skeleton width="6rem" height="0.75rem" />
                  <Skeleton width="9rem" height="1rem" />
                </div>
              ))}
            </div>
          </div>
        ))}
        {[0, 1].map((index) => (
          <div className="student-panel student-documents grid gap-3" key={index}>
            <Skeleton width="9rem" height="1.125rem" />
            <Skeleton width="16rem" height="0.875rem" />
          </div>
        ))}
      </div>
    </div>
  )
}
