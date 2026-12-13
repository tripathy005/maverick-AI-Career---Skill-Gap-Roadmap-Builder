import { Skeleton } from '../common/Skeleton.jsx'

export default function JobsSkeleton() {
  return (
    <div className="jobs-page" role="status" aria-busy="true">
      <span className="sr-only">Loading jobs and internships.</span>
      <div className="dashboard-page-header" aria-hidden="true">
        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2">
          <Skeleton width="8rem" height="0.75rem" />
          <Skeleton width="22rem" height="2.25rem" />
          <Skeleton width="18rem" height="0.875rem" />
        </div>
        <Skeleton className="shrink-0" width="9rem" height="2.75rem" />
      </div>
      <div className="job-stats-grid" aria-hidden="true">
        {[0, 1, 2, 3].map((index) => (
          <div className="job-stat-card" key={index}>
            <Skeleton className="job-stat-icon" />
            <div className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)] gap-2">
              <Skeleton width="8rem" height="0.75rem" />
              <Skeleton width="3rem" height="1.5rem" />
              <Skeleton width="6rem" height="0.75rem" />
            </div>
          </div>
        ))}
      </div>
      <div className="portal-card" aria-hidden="true">
        <div className="portal-card-head">
          <div className="grid gap-2">
            <Skeleton width="6rem" height="0.75rem" />
            <Skeleton width="12rem" height="1.125rem" />
          </div>
        </div>
        <div className="job-filter-panel">
          <div className="job-tabs">
            {[0, 1, 2, 3].map((index) => <Skeleton key={index} width="6.5rem" height="2rem" />)}
          </div>
          <div className="job-filter-controls">
            <div className="job-search min-w-0"><Skeleton height="2.5rem" /></div>
            {[0, 1, 2, 3, 4, 5].map((index) => (
              <Skeleton className="flex-[1_1_6rem]" key={index} width="6rem" height="2.5rem" />
            ))}
          </div>
          <Skeleton width="6rem" height="0.75rem" />
        </div>
        <div className="job-card-grid">
          {[0, 1, 2].map((index) => (
            <div className="job-card grid gap-3" key={index}>
              <div className="job-card-top">
                <Skeleton width="2.75rem" height="2.75rem" />
                <div className="job-card-heading grid grid-cols-[minmax(0,1fr)] gap-2">
                  <Skeleton width="12rem" height="1.125rem" />
                  <Skeleton width="7rem" height="0.75rem" />
                </div>
                <Skeleton className="shrink-0" width="2.5rem" height="2.5rem" />
              </div>
              <Skeleton width="78%" height="0.875rem" />
              <Skeleton width="95%" height="0.875rem" />
              <div className="job-card-actions">
                <Skeleton width="6rem" height="2.25rem" />
                <Skeleton width="6rem" height="2.25rem" />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
