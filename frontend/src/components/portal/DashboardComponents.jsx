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

export function ProgressBar({ value, label, tone = 'blue' }) {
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
        aria-label={label || 'Progress'}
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

export function AssessmentChart({ data }) {
  const points = data
    .map((item, index) => `${index * 25 + 5},${112 - item.score * 0.85}`)
    .join(' ')
  return (
    <div className="chart-wrap">
      <div className="chart-summary">
        <div>
          <span className="trend-value">+20%</span>
          <span className="trend-label">improvement over 5 weeks</span>
        </div>
        <span className="chart-legend">
          <i /> Score
        </span>
      </div>
      <div
        className="chart"
        role="img"
        aria-label="Illustrative assessment performance increased from 58 percent in week 1 to 78 percent in week 5."
      >
        <div className="chart-y-axis">
          <span>100%</span>
          <span>75%</span>
          <span>50%</span>
          <span>25%</span>
          <span>0%</span>
        </div>
        <svg
          viewBox="0 0 110 120"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path className="chart-area" d={`M ${points} L 105 112 L 5 112 Z`} />
          <polyline className="chart-line" points={points} />
          {data.map((item, index) => (
            <circle
              key={item.label}
              cx={index * 25 + 5}
              cy={112 - item.score * 0.85}
              r="2.2"
            >
              <title>{`${item.label}: ${item.score}% illustrative score`}</title>
            </circle>
          ))}
        </svg>
        <div className="chart-x-axis">
          {data.map((item) => (
            <span key={item.label}>{item.label}</span>
          ))}
        </div>
      </div>
      <p className="chart-caption">
        Scores are illustrative demo data and are not assessment results.
      </p>
    </div>
  )
}

export function SkillGapList({ skills }) {
  return (
    <div className="skill-list">
      {skills.map((skill) => (
        <article className="skill-row" key={skill.name}>
          {(() => {
            const gap = Math.max(skill.target - skill.current, 0)
            return (
              <>
                <div className="skill-row-top">
                  <div>
                    <strong>{skill.name}</strong>
                    <span>
                      {gap === 0 ? 'On target' : `${gap}% remaining gap`}
                    </span>
                  </div>
                  <small>
                    Current {skill.current}% · Target {skill.target}%
                  </small>
                </div>
                <div className="skill-track">
                  <span
                    className="skill-target"
                    style={{ width: `${skill.target}%` }}
                  />
                  <span
                    className={`skill-current skill-current--${skill.tone}`}
                    style={{ width: `${skill.current}%` }}
                  />
                </div>
                <div className="skill-row-bottom">
                  <span>Demonstrated proficiency</span>
                  <button type="button" className="text-action" disabled>
                    {skill.action} <ArrowRight aria-hidden="true" />
                  </button>
                </div>
              </>
            )
          })()}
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
          key={milestone.title}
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
                <ProgressBar value={milestone.progress} label="" />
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
        <caption className="sr-only">Recent illustrative assessments</caption>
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
            <tr key={assessment.name}>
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
                <button
                  type="button"
                  className="icon-action"
                  disabled
                  title="Results will be available after assessment integration"
                >
                  <ChevronRight aria-hidden="true" />
                </button>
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

export function ErrorState({ onRetry }) {
  return (
    <div className="error-state" role="alert">
      <CircleAlert aria-hidden="true" />
      <h3>We couldn’t load the demo dashboard</h3>
      <p>
        Please try again. Technical details are intentionally hidden from the
        interface.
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
