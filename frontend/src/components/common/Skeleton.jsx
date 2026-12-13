export function Skeleton({
  as: Component = 'span',
  width,
  height,
  radius,
  className = '',
}) {
  const style = {
    ...(width ? { '--skeleton-width': width } : {}),
    ...(height ? { '--skeleton-height': height } : {}),
    ...(radius ? { '--skeleton-radius': radius } : {}),
  }
  return (
    <Component
      className={`skeleton-block block min-w-0 max-w-full
        w-[var(--skeleton-width,100%)] h-[var(--skeleton-height,1rem)]
        rounded-[var(--skeleton-radius,0.45rem)] [background-size:200%_100%]!
        [background-image:var(--skeleton-image,var(--background-image-skeleton))]!
        motion-safe:animate-skeleton-shimmer ${className}`.trim()}
      style={style}
      aria-hidden="true"
    />
  )
}

export function SkeletonText({ className = '' }) {
  return <Skeleton className={`skeleton-text ${className}`.trim()} />
}

export function SkeletonHeading({ className = '' }) {
  return <Skeleton className={`skeleton-heading ${className}`.trim()} />
}

export function SkeletonCircle({ className = '' }) {
  return <Skeleton className={`skeleton-circle ${className}`.trim()} />
}

export function SkeletonAvatar({ className = '' }) {
  return <Skeleton className={`skeleton-avatar ${className}`.trim()} />
}

export function SkeletonButton({ className = '' }) {
  return <Skeleton className={`skeleton-button ${className}`.trim()} />
}

export function SkeletonCard({ className = '', children }) {
  return (
    <div className={`skeleton-card ${className}`.trim()} aria-hidden="true">
      {children || <SkeletonText />}
    </div>
  )
}

export function SkeletonTableRow({ columns = 4 }) {
  return (
    <div className="skeleton-table-row" aria-hidden="true">
      {Array.from({ length: columns }, (_, index) => (
        <Skeleton key={index} className="skeleton-table-cell" />
      ))}
    </div>
  )
}

export function SkeletonChart({ className = '' }) {
  return <Skeleton className={`skeleton-chart ${className}`.trim()} />
}

export function SkeletonProgress({ className = '' }) {
  return <Skeleton className={`skeleton-progress ${className}`.trim()} />
}
