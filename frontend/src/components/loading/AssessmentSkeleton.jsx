import { Skeleton } from '../common/Skeleton.jsx'

export default function AssessmentSkeleton() {
  return (
    <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5" role="status" aria-busy="true">
      <span className="sr-only">Loading assessments.</span>
      <div className="assessment-page-head grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2" aria-hidden="true">
        <Skeleton width="24rem" height="2.25rem" />
        <Skeleton width="17rem" height="0.875rem" />
      </div>
      <div className="assessment-overview min-w-0" aria-hidden="true">
        <div className="assessment-tabs pb-2">
          <Skeleton width="8.5rem" height="2rem" />
          <Skeleton width="5rem" height="2rem" />
        </div>
        <div className="assessment-card">
          <div className="assessment-card-main grid grid-cols-[minmax(0,1fr)] content-start gap-2.5">
            <Skeleton width="7rem" height="0.875rem" />
            <Skeleton width="19rem" height="1.75rem" />
            <Skeleton width="95%" height="0.875rem" />
            <Skeleton width="65%" height="0.875rem" />
            <div className="mt-2 flex flex-wrap gap-2">
              <Skeleton width="5.5rem" height="1.5rem" radius="999px" />
              <Skeleton width="4rem" height="1.5rem" radius="999px" />
            </div>
          </div>
          <div className="assessment-card-aside gap-3">
            <Skeleton width="8rem" height="1.5rem" radius="999px" />
            <Skeleton width="12rem" height="0.875rem" />
            <Skeleton width="10rem" height="0.875rem" />
            <Skeleton width="12rem" height="2.75rem" />
          </div>
        </div>
      </div>
    </div>
  )
}
