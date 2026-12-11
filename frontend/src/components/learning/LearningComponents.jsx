import {
  Bookmark,
  Check,
  Clock3,
  Code2,
  FileText,
  Filter,
  FolderKanban,
  PlayCircle,
  Search,
  Video,
  X,
} from 'lucide-react'
import { isSafeExternalUrl } from '../../utils/resourceValidation.js'

const categoryIcons = {
  Videos: Video,
  Courses: PlayCircle,
  Documentation: FileText,
  Practice: Code2,
  Projects: FolderKanban,
}

export function LearningStatCard({
  icon: Icon,
  label,
  value,
  detail,
  tone = 'blue',
}) {
  return (
    <article className="learning-stat-card">
      <span className={`learning-stat-icon learning-stat-icon--${tone}`}>
        <Icon aria-hidden="true" />
      </span>
      <div>
        <p>{label}</p>
        <strong>{value}</strong>
        <small>{detail}</small>
      </div>
    </article>
  )
}

export function LearningResourceCard({ resource, onToggleSaved, onProgress }) {
  const Icon = categoryIcons[resource.category] || FileText
  const hasVerifiedUrl = isSafeExternalUrl(resource.url)
  return (
    <article className="learning-resource-card">
      <div className="resource-card-top">
        <span className="resource-category">
          <Icon aria-hidden="true" /> {resource.category}
        </span>
        <button
          type="button"
          className={`bookmark-button ${resource.saved ? 'is-saved' : ''}`}
          aria-pressed={resource.saved}
          aria-label={
            resource.saved
              ? `Remove ${resource.title} from saved resources`
              : `Save ${resource.title}`
          }
          onClick={() => onToggleSaved(resource.id)}
        >
          <Bookmark aria-hidden="true" />
        </button>
      </div>
      <h3>{resource.title}</h3>
      <p className="resource-description">{resource.description}</p>
      <div className="resource-details">
        <span>{resource.skill}</span>
        <span>{resource.difficulty}</span>
        <span>
          <Clock3 aria-hidden="true" /> {resource.duration}
        </span>
      </div>
      <div className="resource-provider">
        <span>{resource.provider}</span>
        <span>{resource.cost}</span>
      </div>
      <p className="resource-reason">{resource.reason}</p>
      {resource.status !== 'Not Started' && (
        <div className="resource-progress">
          <div className="progress-label">
            <span>
              {resource.status === 'Completed'
                ? 'Development preview complete'
                : 'Development preview progress'}
            </span>
            <strong>{resource.progress}%</strong>
          </div>
          <div
            className="portal-progress"
            role="progressbar"
            aria-label={`${resource.title} preview progress`}
            aria-valuenow={resource.progress}
            aria-valuemin="0"
            aria-valuemax="100"
          >
            <span
              className="portal-progress-fill portal-progress-fill--blue"
              style={{ width: `${resource.progress}%` }}
            />
          </div>
        </div>
      )}
      <button
        type="button"
        className="button button--secondary button--small resource-action"
        disabled={
          !hasVerifiedUrl &&
          resource.status !== 'Not Started' &&
          resource.status !== 'In Progress'
        }
        onClick={() => onProgress(resource.id)}
      >
        {hasVerifiedUrl
          ? 'Open Resource'
          : resource.status === 'Not Started'
            ? 'Start Learning'
            : resource.status === 'In Progress'
              ? 'Continue Learning'
              : 'Completed'}
        {resource.status === 'Completed' && <Check aria-hidden="true" />}
      </button>
      {!hasVerifiedUrl && (
        <small className="resource-disabled-note">
          Illustrative record · external link unavailable
        </small>
      )}
    </article>
  )
}

export function ContinueLearning({ resources, onProgress }) {
  if (!resources.length)
    return (
      <div className="learning-inline-empty">
        No learning is in progress yet. Start a resource below to see it here.
      </div>
    )
  return (
    <div className="continue-learning-list">
      {resources.map((resource) => (
        <article className="continue-learning-item" key={resource.id}>
          <span className="continue-icon">
            <PlayCircle aria-hidden="true" />
          </span>
          <div>
            <h3>{resource.title}</h3>
            <p>
              {resource.skill} · Module{' '}
              {Math.max(1, Math.ceil(resource.progress / 20))} of 5
            </p>
            <div className="resource-progress">
              <div className="progress-label">
                <span>{resource.progress}% complete</span>
                <strong>{resource.duration}</strong>
              </div>
              <div
                className="portal-progress"
                role="progressbar"
                aria-label={`${resource.title} preview progress`}
                aria-valuenow={resource.progress}
                aria-valuemin="0"
                aria-valuemax="100"
              >
                <span
                  className="portal-progress-fill portal-progress-fill--blue"
                  style={{ width: `${resource.progress}%` }}
                />
              </div>
            </div>
          </div>
          <button
            type="button"
            className="button button--primary button--small"
            onClick={() => onProgress(resource.id)}
          >
            Continue
          </button>
        </article>
      ))}
    </div>
  )
}

export function LearningFilters({
  filters,
  resources,
  activeFilterCount,
  onUpdate,
  onClear,
}) {
  const skills = [
    ...new Set(resources.map((resource) => resource.skill)),
  ].sort()
  const fields = [
    [
      'category',
      'Resource type',
      [
        'All Resources',
        'Videos',
        'Courses',
        'Documentation',
        'Practice',
        'Projects',
      ],
    ],
    [
      'difficulty',
      'Difficulty',
      ['All Levels', 'Beginner', 'Intermediate', 'Advanced'],
    ],
    ['skill', 'Skill', ['All Skills', ...skills]],
    [
      'status',
      'Learning status',
      ['All', 'Not Started', 'In Progress', 'Completed', 'Saved'],
    ],
    ['cost', 'Cost', ['All', 'Free', 'Paid']],
    [
      'sort',
      'Sort by',
      ['Recommended', 'Shortest duration', 'Longest duration', 'Title A–Z'],
    ],
  ]
  return (
    <div className="learning-filter-panel">
      <div className="learning-search">
        <Search aria-hidden="true" />
        <label className="sr-only" htmlFor="learning-search">
          Search learning resources
        </label>
        <input
          id="learning-search"
          value={filters.query}
          onChange={(event) => onUpdate('query', event.target.value)}
          placeholder="Search by title, skill, technology or provider"
        />
      </div>
      <div className="learning-filter-row">
        <span className="filter-heading">
          <Filter aria-hidden="true" /> Filter resources
        </span>
        {fields.map(([key, label, options]) => (
          <label className="learning-filter" key={key}>
            <span>{label}</span>
            <select
              value={filters[key]}
              onChange={(event) => onUpdate(key, event.target.value)}
              aria-label={label}
            >
              {options.map((option) => (
                <option key={option}>{option}</option>
              ))}
            </select>
          </label>
        ))}
        {(activeFilterCount > 0 || filters.query) && (
          <button type="button" className="clear-filters" onClick={onClear}>
            <X aria-hidden="true" /> Clear filters
          </button>
        )}
      </div>
    </div>
  )
}

export function LearningEmptyState({ onStart }) {
  return (
    <div className="learning-empty-state">
      <span>
        <BookOpenIcon />
      </span>
      <h3>Your learning recommendations are not available yet</h3>
      <p>
        Complete your career profile and future assessment to receive resources
        aligned with your goals.
      </p>
      <button
        type="button"
        className="button button--primary button--small"
        onClick={onStart}
      >
        Go to Student Onboarding
      </button>
    </div>
  )
}

function BookOpenIcon() {
  return <FileText aria-hidden="true" />
}
