import {
  ArrowRight,
  BarChart3,
  BookOpen,
  BriefcaseBusiness,
  Check,
  ChevronRight,
  CircleAlert,
  Clock3,
  FileText,
  Flame,
  GraduationCap,
  Info,
  LockKeyhole,
  PlayCircle,
  RefreshCw,
  Target,
  TrendingUp,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import AuthStatusMessage from '../auth/AuthStatusMessage.jsx'

const icons = {
  assessment: BarChart3,
  roadmap: Target,
  skills: TrendingUp,
  courses: GraduationCap,
}

export function PageHeader({ eyebrow, title, description, action }) {
  return (
    <div className="dashboard-page-header">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      {action}
    </div>
  )
}

export function SectionCard({
  title,
  eyebrow,
  action,
  children,
  className = '',
}) {
  return (
    <section className={`portal-card ${className}`}>
      <div className="portal-card-head">
        {eyebrow ? (
          <div>
            <p className="card-eyebrow">{eyebrow}</p>
            <h3>{title}</h3>
          </div>
        ) : (
          <h3>{title}</h3>
        )}
        {action}
      </div>
      {children}
    </section>
  )
}

export function StatCard({ stat }) {
  const Icon = icons[stat.icon] || Target
  return (
    <article className="stat-card">
      <span className={`stat-icon stat-icon--${stat.tone}`}>
        <Icon aria-hidden="true" />
      </span>
      <div>
        <p>{stat.label}</p>
        <strong>{stat.value}</strong>
        <small>{stat.detail}</small>
      </div>
    </article>
  )
}

export function ProgressBar({ value, label, tone = 'blue', ariaLabel }) {
  return (
    <div className="progress-wrap">
      {label && (
        <div className="progress-label">
          <span>{label}</span>
          <strong>{value}%</strong>
        </div>
      )}
      <div
        className="portal-progress"
        role="progressbar"
        aria-valuenow={value}
        aria-valuemin="0"
        aria-valuemax="100"
        aria-label={ariaLabel || label || 'Progress'}
      >
        <span
          className={`portal-progress-fill portal-progress-fill--${tone}`}
          style={{ width: `${value}%` }}
        />
      </div>
    </div>
  )
}

export function StatusBadge({ status }) {
  return (
    <span
      className={`status-badge status-badge--${status.toLowerCase().replace(' ', '-')}`}
    >
      {status}
    </span>
  )
}

// Plots one point per completed assessment: correct answers out of `max`, oldest to newest.
export function AssessmentChart({
  data,
  max = 10,
  caption = 'Each point is one completed assessment, oldest to newest.',
  description = 'Your assessment scores',
}) {
  if (!data.length) return null

  const last = data[data.length - 1]
  const previous = data.length > 1 ? data[data.length - 2] : null
  const change = previous ? last.score - previous.score : 0
  const step = max / 5
  const ticks = Array.from({ length: 6 }, (_, index) => max - index * step)
  const points = data.map((item, index) => ({
    ...item,
    x: 4 + (index * 92) / Math.max(data.length - 1, 1),
    y: 100 - (Math.min(Math.max(item.score, 0), max) / max) * 100,
  }))
  const line = points.map(({ x, y }) => `${x},${y}`).join(' ')
  const area = `M ${line.replaceAll(' ', ' L ')} L ${points.at(-1).x},100 L ${points[0].x},100 Z`

  return (
    <div className="chart-wrap">
      <div className="chart-summary">
        <strong className="trend-value">
          {last.score}/{max}
        </strong>
        <span className="trend-label">
          {previous
            ? `${change > 0 ? '▲ +' : change < 0 ? '▼ ' : 'No change · '}${change === 0 ? '' : `${change} from your previous test · `}latest on ${last.label}`
            : `Your first assessment · ${last.label}`}
        </span>
      </div>
      <div
        className="assessment-chart"
        role="img"
        aria-label={`${description}: ${data.map(({ label, score }) => `${label} ${score} out of ${max}`).join(', ')}`}
      >
        <div className="chart-y-axis" aria-hidden="true">
          {ticks.map((tick) => <span key={tick}>{tick}</span>)}
        </div>
        <div className="chart-plot" aria-hidden="true">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none">
            {ticks.map((tick) => {
              const y = 100 - (tick / max) * 100
              return (
                <line key={tick} x1="0" x2="100" y1={y} y2={y} className="chart-gridline" vectorEffect="non-scaling-stroke" />
              )
            })}
            <path d={area} className="chart-area" />
            <polyline points={line} className="chart-line" vectorEffect="non-scaling-stroke" />
          </svg>
          {points.map(({ label, score, x, y }, index) => (
            <span
              className={`chart-point ${index === points.length - 1 ? 'chart-point--last' : ''}`}
              key={`${label}-${index}`}
              style={{ left: `${x}%`, top: `${y}%` }}
              title={`${label}: ${score}/${max}`}
            />
          ))}
        </div>
        <div className={`chart-x-axis ${data.length > 4 ? 'chart-x-axis--dense' : ''}`} aria-hidden="true">
          {data.map((item, index) => <span key={`${item.label}-${index}`}>{item.label}</span>)}
        </div>
      </div>
      <p className="chart-caption">{caption}</p>
    </div>
  )
}
function skillGapText(skill) {
  if (skill.current === null) {
    return skill.evidence === 'insufficient_evidence'
      ? 'More answers needed'
      : 'Not assessed yet'
  }
  return skill.gap === 0 ? 'On target' : `${skill.gap}% remaining gap`
}

export function SkillGapList({ skills }) {
  return (
    <div className="skill-list">
      {skills.map((skill) => (
        <article className="skill-row" key={skill.name}>
          <div className="skill-row-top">
            <div>
              <strong>{skill.name}</strong>
              <span>{skillGapText(skill)}</span>
            </div>
            <small>
              {skill.current === null
                ? `Target ${skill.target}%`
                : `Current ${skill.current}% · Target ${skill.target}%`}
            </small>
          </div>
          <div className="skill-track">
            <span
              className="skill-target"
              style={{ width: `${skill.target}%` }}
            />
            {skill.current !== null && (
              <span
                className={`skill-current skill-current--${skill.tone}`}
                style={{ width: `${skill.current}%` }}
              />
            )}
          </div>
          <div className="skill-row-bottom">
            <span>Demonstrated proficiency</span>
            {skill.to ? (
              <Link className="text-action" to={skill.to}>
                {skill.action} <ArrowRight aria-hidden="true" />
              </Link>
            ) : (
              <button type="button" className="text-action" disabled>
                {skill.action} <ArrowRight aria-hidden="true" />
              </button>
            )}
          </div>
        </article>
      ))}
    </div>
  )
}

export function RoadmapTimeline({ milestones }) {
  return (
    <div className="roadmap-timeline">
      {milestones.map((milestone) => (
        <article
          className={`roadmap-item roadmap-item--${milestone.status.toLowerCase().replace(' ', '-')}`}
          key={milestone.id ?? milestone.title}
        >
          <div className="roadmap-marker" aria-hidden="true">
            {milestone.status === 'Completed' ? (
              <Check />
            ) : milestone.status === 'In Progress' ? (
              <Flame />
            ) : (
              <span />
            )}
          </div>
          <div className="roadmap-item-body">
            <div className="roadmap-item-head">
              <div>
                <StatusBadge status={milestone.status} />
                <h4>{milestone.title}</h4>
              </div>
              <span className="roadmap-duration">
                <Clock3 aria-hidden="true" /> {milestone.duration}
              </span>
            </div>
            <p>{milestone.description}</p>
            <div className="roadmap-meta">
              <span>{milestone.skills}</span>
              {milestone.status !== 'Upcoming' && (
                <ProgressBar
                  value={milestone.progress}
                  label=""
                  ariaLabel={`${milestone.title} progress`}
                />
              )}
            </div>
          </div>
        </article>
      ))}
    </div>
  )
}

export function LearningResourceCard({ resource }) {
  return (
    <article className="learning-card">
      <span className="resource-type">
        <PlayCircle aria-hidden="true" /> {resource.type}
      </span>
      <h4>{resource.title}</h4>
      <p>
        {resource.skill} · {resource.level} · {resource.duration}
      </p>
      <div className="learning-card-footer">
        <small>{resource.provider}</small>
        <button
          type="button"
          disabled
          title="External resource unavailable in demo data"
        >
          Unavailable
        </button>
      </div>
    </article>
  )
}

export function AssessmentsTable({ assessments }) {
  return (
    <div className="assessment-table-wrap">
      <table className="assessment-table">
        <caption className="sr-only">Recent assessments</caption>
        <thead>
          <tr>
            <th scope="col">Assessment</th>
            <th scope="col">Type</th>
            <th scope="col">Date</th>
            <th scope="col">Score</th>
            <th scope="col">Status</th>
            <th scope="col">
              <span className="sr-only">Action</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {assessments.map((assessment) => (
            <tr key={assessment.id ?? assessment.name}>
              <td>
                <strong>{assessment.name}</strong>
                <small>{assessment.related}</small>
              </td>
              <td>{assessment.type}</td>
              <td>{assessment.date}</td>
              <td>{assessment.score}</td>
              <td>
                <StatusBadge status={assessment.status} />
              </td>
              <td>
                <Link
                  className="icon-action"
                  to="/assessments"
                  title="Open assessments"
                  aria-label="Open assessments"
                >
                  <ChevronRight aria-hidden="true" />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function WeeklyAssessmentCard() {
  return (
    <SectionCard title="Weekly reassessment" eyebrow="Keep your momentum">
      <div className="weekly-card">
        <div className="weekly-icon">
          <RefreshCw aria-hidden="true" />
        </div>
        <div>
          <strong>Sunday reassessment</strong>
          <p>Next scheduled check-in · 15 Dec 2026</p>
          <small>Previous illustrative score: 74%</small>
        </div>
        <Link
          className="button button--secondary button--small"
          to="/assessments"
        >
          View Assessment
        </Link>
      </div>
      <p className="demo-disclaimer">
        <Info aria-hidden="true" /> Availability and scheduling are controlled
        by the backend in the complete experience.
      </p>
    </SectionCard>
  )
}

export function QuickActionCard({
  icon: Icon,
  title,
  description,
  available = false,
  to,
}) {
  const content = (
    <>
      <span>
        <Icon aria-hidden="true" />
      </span>
      <div>
        <h4>{title}</h4>
        <p>{description}</p>
      </div>
      {available ? (
        <ArrowRight aria-hidden="true" />
      ) : (
        <LockKeyhole aria-hidden="true" />
      )}
    </>
  )

  if (to) {
    return (
      <Link className="quick-action" to={to}>
        {content}
      </Link>
    )
  }

  return (
    <article
      className={`quick-action ${!available ? 'quick-action--disabled' : ''}`}
    >
      {content}
    </article>
  )
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="empty-state">
      <span>
        <BookOpen aria-hidden="true" />
      </span>
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  )
}

export function LoadingSkeleton() {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <span className="loading-spinner" aria-hidden="true" />
      <p>Loading your student workspace…</p>
      <div className="skeleton-grid">
        <i />
        <i />
        <i />
        <i />
      </div>
    </div>
  )
}

export function ErrorState({ onRetry, message }) {
  return (
    <div className="error-state" role="alert">
      <CircleAlert aria-hidden="true" />
      <h3>We couldn’t load your dashboard</h3>
      <p>
        {message ||
          'Please try again. Technical details are intentionally hidden from the interface.'}
      </p>
      <button
        type="button"
        className="button button--secondary button--small"
        onClick={onRetry}
      >
        Try again
      </button>
    </div>
  )
}

export function PlaceholderCard({ title, eyebrow, description }) {
  return (
    <SectionCard title={title} eyebrow={eyebrow}>
      <EmptyState
        title="Available soon"
        description={
          description ||
          'This section will show your own data once it is connected to your account.'
        }
      />
    </SectionCard>
  )
}

export function CreateRoadmapState({ studentName = 'there', goal, onCreate, pending, error }) {
  return (
    <div className="new-student-state">
      <div>
        <span className="new-student-icon">
          <Target aria-hidden="true" />
        </span>
        <p className="eyebrow">Onboarding complete</p>
        <h2>Create your career roadmap.</h2>
        <p>
          Welcome, {studentName}. We will build a step-by-step roadmap for{' '}
          {goal ? <strong>{goal}</strong> : 'the target role in your profile'},
          with checkpoints, estimated durations and assessments matched to each
          stage.
        </p>
        {pending && (
          <p role="status" aria-live="polite">
            Creating your roadmap. The first roadmap for a role can take up to
            a minute.
          </p>
        )}
        {error && <AuthStatusMessage type="error">{error}</AuthStatusMessage>}
      </div>
      <div className="new-student-actions">
        <button
          type="button"
          className="button button--primary"
          onClick={onCreate}
          disabled={pending}
          aria-busy={pending}
        >
          {pending ? 'Creating Roadmap…' : 'Create Career Roadmap'}
        </button>
        <Link className="button button--secondary" to="/profile">
          Review Target Role
        </Link>
      </div>
    </div>
  )
}

export function NewStudentState({ studentName = 'there' }) {
  return (
    <div className="new-student-state">
      <div>
        <span className="new-student-icon">
          <GraduationCap aria-hidden="true" />
        </span>
        <p className="eyebrow">Career profile not available yet</p>
        <h2>Your career roadmap starts here.</h2>
        <p>
          Welcome, {studentName}. Choose a direction and complete onboarding to
          prepare a focused learning plan. No assessment results or roadmap have
          been generated yet.
        </p>
      </div>
      <div className="new-student-actions">
        <Link className="button button--primary" to="/onboarding">
          Complete Student Onboarding
        </Link>
        <button
          type="button"
          className="button button--secondary"
          disabled
          title="Career goals will be available in a future phase"
        >
          Choose Career Goal
        </button>
        <button type="button" className="button button--secondary" disabled>
          Take Initial Assessment
        </button>
      </div>
    </div>
  )
}
