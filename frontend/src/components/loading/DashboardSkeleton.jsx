import { Skeleton, SkeletonChart, SkeletonProgress } from '../common/Skeleton.jsx'

const lines = 'grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2'
const tone = '[--skeleton-image:var(--background-image-skeleton-neutral)]'
const wrapLine = 'hidden [@media(max-width:560px)]:block'
const title = '[@media(max-width:560px)]:my-1'
const action = 'flex-[0_1_auto] [@media(max-width:560px)]:h-[2.625rem]! [@media(max-width:560px)]:flex-1'

function Lines({ widths }) {
  return (
    <div className={lines}>
      {widths.map((width, index) => <Skeleton key={index} width={width} height="0.75rem" />)}
    </div>
  )
}

function Section({ children }) {
  return (
    <div className="portal-card">
      <div className="portal-card-head">
        <Lines widths={['6rem', '12rem']} />
      </div>
      {children}
    </div>
  )
}

export function DashboardStatSkeleton() {
  return (
    <div className={`stat-card ${tone} [@media(max-width:560px)]:min-h-[9.5rem]`} aria-hidden="true">
      <Skeleton className="stat-icon block! rounded-[0.45rem]!" width="2.4rem" height="2.4rem" />
      <div className={`${lines} w-full flex-1`}>
        <Skeleton width="92%" height="0.625rem" />
        <Skeleton width="42%" height="1.375rem" />
        <Skeleton width="100%" height="0.625rem" />
        <Skeleton className={wrapLine} width="66%" height="0.625rem" />
      </div>
    </div>
  )
}

export function DashboardChartSkeleton() {
  return (
    <div className={`${lines} ${tone}`} aria-hidden="true">
      <Skeleton width="8rem" height="1.5rem" />
      <SkeletonChart className="h-[17rem]! [@media(max-width:560px)]:h-[13rem]!" />
      <Skeleton width="85%" height="0.75rem" />
    </div>
  )
}

export function DashboardSkillsSkeleton() {
  return (
    <div className={tone} aria-hidden="true">
      {[0, 1, 2].map((index) => (
        <div className={`skill-row ${lines}`} key={index}>
          <Lines widths={[index === 1 ? '7rem' : '5rem', '9rem']} />
          <SkeletonProgress />
          <Skeleton width="7rem" height="0.625rem" />
        </div>
      ))}
    </div>
  )
}

export function DashboardActivitySkeleton() {
  return (
    <div className={tone} aria-hidden="true">
      {[0, 1, 2].map((row) => (
        <div key={row} className="grid grid-cols-[minmax(0,2fr)_repeat(5,minmax(0,1fr))] gap-3 border-t border-[var(--color-border)] py-3.5">
          {['90%', '78%', '65%', '52%', '76%', '44%'].map((width) => (
            <Skeleton key={width} width={width} height="0.75rem" />
          ))}
        </div>
      ))}
    </div>
  )
}

export function DashboardReadinessSkeleton() {
  return (
    <div className={tone} aria-hidden="true">
      <div className="readiness-score">
        <Skeleton width="3rem" height="2rem" />
        <SkeletonProgress />
      </div>
      <ul className="readiness-list">
        {[0, 1, 2].map((index) => (
          <li key={index}>
            <Skeleton width="1.5rem" height="1.5rem" radius="50%" />
            <Lines widths={['8rem', '10rem']} />
          </li>
        ))}
      </ul>
      <Skeleton width="6rem" height="0.75rem" />
    </div>
  )
}

export default function DashboardSkeleton() {
  return (
    <div className={`dashboard-skeleton ${tone}`}>
      <span className="sr-only" role="status">Loading dashboard</span>
      <div aria-hidden="true" aria-busy="true">
        <div className="dashboard-page-header">
          <div className={`${lines} w-[min(34rem,100%)] [@media(max-width:560px)]:gap-3`}>
            <Skeleton width="6rem" height="0.75rem" />
            <Skeleton className={title} width="34rem" height="clamp(1.75rem, 4vw, 2.5rem)" />
            <Skeleton className={`${wrapLine} ${title}`} width="42%" height="1.75rem" />
            <Skeleton width="24rem" height="0.875rem" />
            <Skeleton className={wrapLine} width="30%" height="0.875rem" />
          </div>
          <div className="header-actions [@media(max-width:560px)]:w-full">
            <Skeleton className={action} width="8.5rem" height="2.25rem" />
            <Skeleton className={action} width="9.5rem" height="2.25rem" />
          </div>
        </div>
        <div className="welcome-card [--skeleton-image:var(--background-image-skeleton)]">
          <div className={`${lines} flex-1 [@media(max-width:820px)]:w-full`}>
            <Skeleton width="5rem" height="0.75rem" />
            <Skeleton width="16rem" height="clamp(1.5rem, 3vw, 2rem)" />
            <Skeleton width="19rem" height="0.875rem" />
            <Skeleton className={wrapLine} width="45%" height="0.75rem" />
          </div>
          <div className={`welcome-progress ${lines}`}>
            <Skeleton width="8rem" height="0.75rem" />
            <SkeletonProgress />
            <Skeleton width="85%" height="0.75rem" />
          </div>
        </div>
        <div className="stats-grid">
          {[0, 1, 2, 3].map((index) => <DashboardStatSkeleton key={index} />)}
        </div>
        <div className="dashboard-two-column">
          <Section><DashboardChartSkeleton /></Section>
          <Section><DashboardReadinessSkeleton /></Section>
        </div>
        <Section><DashboardSkillsSkeleton /></Section>
        <Section>
          <div className="roadmap-timeline">
            {[0, 1, 2].map((index) => (
              <div className="roadmap-item" key={index}>
                <div className="roadmap-marker"><Skeleton width="0.75rem" height="0.75rem" radius="50%" /></div>
                <div className={`roadmap-item-body ${lines}`}>
                  <Lines widths={['11rem', '75%']} />
                  <SkeletonProgress />
                </div>
              </div>
            ))}
          </div>
        </Section>
        <div className="dashboard-two-column">
          <Section><Lines widths={['80%', '55%']} /></Section>
          <Section><Lines widths={['75%', '50%']} /></Section>
        </div>
        <Section><DashboardActivitySkeleton /></Section>
        <Section>
          <div className="quick-actions-grid">
            {[0, 1, 2, 3, 4].map((index) => (
              <div className="quick-action" key={index}>
                <Skeleton className="flex-[0_0_1.8rem]" width="1.8rem" height="1.8rem" />
                <Lines widths={['6rem', '4rem']} />
              </div>
            ))}
          </div>
        </Section>
      </div>
    </div>
  )
}
