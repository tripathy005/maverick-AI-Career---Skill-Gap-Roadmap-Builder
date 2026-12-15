import { Skeleton } from '../common/Skeleton.jsx'

export default function JobsSkeleton() {
  return (
    <div className="jobs-page" role="status" aria-busy="true">
      <span className="sr-only">Loading jobs and internships.</span>
      <div className="jobs-heading" aria-hidden="true">
        <div className="grid min-w-0 gap-2">
          <Skeleton width="15rem" height="2rem" />
          <Skeleton width="17rem" height="0.875rem" />
        </div>
        <Skeleton width="9rem" height="2.75rem" />
      </div>
      <div className="job-stats-grid" aria-hidden="true">
        {[0, 1, 2, 3].map((index) => (
          <div className="job-stat-card" key={index}>
            <Skeleton width="7rem" height="0.75rem" />
            <Skeleton width="2.5rem" height="1.5rem" />
            <Skeleton width="5rem" height="0.75rem" />
          </div>
        ))}
      </div>
      <div className="portal-card job-section" aria-hidden="true">
        <div className="job-toolbar">
          <Skeleton width="8rem" height="1.125rem" />
          <div className="job-tabs">
            {[0, 1, 2, 3].map((index) => <Skeleton key={index} width="6.5rem" height="2.5rem" />)}
          </div>
          <div className="job-toolbar-top">
            <div className="job-toolbar-primary">
              <Skeleton height="2.75rem" />
              <div className="job-filter-trigger"><Skeleton width="4rem" height="2.75rem" /></div>
            </div>
            <div className="job-toolbar-secondary">
              <div className="job-category-control"><Skeleton height="2.75rem" /></div>
              <Skeleton height="2.75rem" />
            </div>
          </div>
          <Skeleton width="6rem" height="0.75rem" />
        </div>
        <div className="job-card-grid">
          {[0, 1, 2].map((index) => (
            <div className="job-card" key={index}>
              <div className="job-card-top">
                <Skeleton width="2.5rem" height="2.5rem" />
                <div className="job-card-heading grid min-w-0 gap-2">
                  <Skeleton width="12rem" height="1.125rem" />
                  <Skeleton width="7rem" height="0.75rem" />
                </div>
              </div>
              <Skeleton width="60%" height="0.875rem" />
              <Skeleton width="90%" height="0.875rem" />
              <div className="job-card-actions">
                <Skeleton width="6rem" height="2.75rem" />
                <Skeleton width="6rem" height="2.75rem" />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
