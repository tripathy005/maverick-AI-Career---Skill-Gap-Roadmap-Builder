import {
  Bookmark,
  Check,
  ExternalLink,
  FileText,
  Filter,
  ListVideo,
  PlayCircle,
  Search,
  Trash2,
  Video,
  X,
} from 'lucide-react'
import { isSafeExternalUrl } from '../../utils/resourceValidation.js'

const categoryIcons = {
  Videos: Video,
  'One-shot videos': PlayCircle,
  Playlists: ListVideo,
  Courses: FileText,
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

// Opens the real course or video in a new tab and records the visit ("start") at the same time.
function ResourceLink({ resource, onAction, className, children }) {
  if (!isSafeExternalUrl(resource.url)) {
    return (
      <button type="button" className={className} disabled>
        Link unavailable
      </button>
    )
  }
  return (
    <a
      className={className}
      href={resource.url}
      target="_blank"
      rel="noopener noreferrer"
      onClick={() => onAction(resource.id, 'start')}
    >
      {children} <ExternalLink aria-hidden="true" />
    </a>
  )
}

export function LearningResourceCard({ resource, onAction }) {
  const Icon = categoryIcons[resource.category] || FileText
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
          title={resource.saved ? 'Remove from saved' : 'Add to saved resources'}
          onClick={() => onAction(resource.id, resource.saved ? 'unsave' : 'save')}
        >
          <Bookmark aria-hidden="true" />
        </button>
      </div>
      <h3>{resource.title}</h3>
      {resource.description && <p className="resource-description">{resource.description}</p>}
      <div className="resource-details">
        {resource.skill && <span>{resource.skill}</span>}
        {resource.difficulty && <span>{resource.difficulty}</span>}
        {resource.status !== 'Not Started' && (
          <span className={`resource-status resource-status--${resource.status.toLowerCase().replace(' ', '-')}`}>
            {resource.status === 'Completed' && <Check aria-hidden="true" />} {resource.status}
          </span>
        )}
      </div>
      <div className="resource-provider">
        <span>{resource.provider}</span>
        {resource.cost && <span>{resource.cost}</span>}
      </div>
      <div className="resource-actions">
        <ResourceLink
          resource={resource}
          onAction={onAction}
          className={`button button--${resource.status === 'Not Started' ? 'primary' : 'secondary'} button--small resource-action`}
        >
          {resource.status === 'Not Started'
            ? 'Start Learning'
            : resource.status === 'In Progress'
              ? 'Continue'
              : 'Open again'}
        </ResourceLink>
        {resource.status === 'In Progress' && (
          <button
            type="button"
            className="button button--primary button--small resource-action"
            onClick={() => onAction(resource.id, 'complete')}
          >
            <Check aria-hidden="true" /> Mark as completed
          </button>
        )}
      </div>
    </article>
  )
}

export function ContinueLearning({ resources, onAction }) {
  if (!resources.length)
    return (
      <div className="learning-inline-empty">
        No learning in progress yet. Click Start Learning on a resource below to see it here.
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
              {[resource.provider, resource.category, resource.skill].filter(Boolean).join(' · ')}
            </p>
          </div>
          <div className="continue-learning-actions">
            <ResourceLink
              resource={resource}
              onAction={onAction}
              className="button button--primary button--small"
            >
              Continue
            </ResourceLink>
            <button
              type="button"
              className="button button--secondary button--small"
              onClick={() => onAction(resource.id, 'complete')}
            >
              <Check aria-hidden="true" /> Completed
            </button>
          </div>
        </article>
      ))}
    </div>
  )
}

export function SavedResources({ resources, onAction }) {
  if (!resources.length)
    return (
      <div className="learning-inline-empty">
        Nothing saved yet. Use the bookmark on a resource to keep it here. Saved resources stay
        until you remove them, even when daily recommendations change.
      </div>
    )
  return (
    <div className="continue-learning-list">
      {resources.map((resource) => (
        <article className="continue-learning-item" key={resource.id}>
          <span className="continue-icon">
            <Bookmark aria-hidden="true" />
          </span>
          <div>
            <h3>{resource.title}</h3>
            <p>
              {[resource.provider, resource.category, resource.cost, resource.status !== 'Not Started' && resource.status]
                .filter(Boolean)
                .join(' · ')}
            </p>
          </div>
          <div className="continue-learning-actions">
            <ResourceLink
              resource={resource}
              onAction={onAction}
              className="button button--primary button--small"
            >
              {resource.status === 'Not Started' ? 'Start Learning' : 'Open'}
            </ResourceLink>
            <button
              type="button"
              className="button button--secondary button--small"
              aria-label={`Remove ${resource.title} from saved resources`}
              onClick={() => onAction(resource.id, 'unsave')}
            >
              <Trash2 aria-hidden="true" /> Remove
            </button>
          </div>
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
  const skills = [...new Set(resources.flatMap((resource) => resource.skills))].sort()
  const fields = [
    ['category', 'Resource type', ['All Resources', 'Videos', 'One-shot videos', 'Playlists', 'Courses']],
    ['difficulty', 'Difficulty', ['All Levels', 'Beginner', 'Intermediate', 'Advanced']],
    ['skill', 'Skill', ['All Skills', ...skills]],
    ['status', 'Learning status', ['All', 'Not Started', 'In Progress', 'Completed', 'Saved']],
    ['cost', 'Cost', ['All', 'Free', 'Paid']],
    ['sort', 'Sort by', ['Recommended', 'Title A–Z']],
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
          placeholder="Search by title, skill or provider"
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
