import { useRef, useState } from 'react'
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
import { defaultLearningFilters } from '../../hooks/useLearningFilters.js'

const categoryIcons = {
  Videos: Video,
  'One-shot videos': PlayCircle,
  Playlists: ListVideo,
  Courses: FileText,
}

export function LearningStatCard({
  label,
  value,
  detail,
}) {
  return (
    <article className="learning-stat-card">
      <p>{label}</p>
      <strong>{value ?? '—'}</strong>
      <small>{detail}</small>
    </article>
  )
}

// Opens the real course or video in a new tab and records the visit ("start") at the same time.
function ResourceLink({ resource, onAction, className, children, pending }) {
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
      aria-disabled={pending || undefined}
      onClick={(event) => {
        if (pending) event.preventDefault()
        else onAction(resource.id, 'start')
      }}
    >
      {children} <ExternalLink aria-hidden="true" />
    </a>
  )
}

export function LearningResourceCard({ resource, onAction, pending }) {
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
          aria-busy={pending || undefined}
          aria-disabled={pending || undefined}
          aria-label={
            resource.saved
              ? `Remove ${resource.title} from saved resources`
              : `Save ${resource.title}`
          }
          title={pending ? 'Updating resource' : resource.saved ? 'Remove from saved' : 'Add to saved resources'}
          onClick={() => {
            if (!pending) onAction(resource.id, resource.saved ? 'unsave' : 'save')
          }}
        >
          {resource.saved ? <Check aria-hidden="true" /> : <Bookmark aria-hidden="true" />}
        </button>
      </div>
      <h3>{resource.title}</h3>
      {resource.description && <p className="resource-description">{resource.description}</p>}
      <div className="resource-details">
        {resource.skill && <span>{resource.skill}</span>}
        {resource.difficulty && <span>{resource.difficulty}</span>}
        <span className={`resource-status resource-status--${resource.status.toLowerCase().replace(' ', '-')}`}>
          {resource.status}
        </span>
      </div>
      <div className="resource-provider">
        <span>{resource.provider}</span>
        {resource.cost && <span>{resource.cost}</span>}
      </div>
      <div className="resource-actions">
        <ResourceLink
          resource={resource}
          onAction={onAction}
          pending={pending}
          className={`button button--${resource.status === 'Not Started' ? 'primary' : 'secondary'} button--small resource-action`}
        >
          {resource.status === 'Not Started'
            ? 'Start learning'
            : resource.status === 'In Progress'
              ? 'Continue learning'
              : 'Open again'}
        </ResourceLink>
        {resource.status === 'In Progress' && (
          <button
            type="button"
            className="button button--secondary button--small resource-action"
            disabled={pending}
            onClick={() => onAction(resource.id, 'complete')}
          >
            <Check aria-hidden="true" /> Mark complete
          </button>
        )}
      </div>
    </article>
  )
}

export function ContinueLearning({ resources, onAction, pendingIds }) {
  if (!resources.length)
    return (
      <div className="learning-inline-empty">
        <PlayCircle aria-hidden="true" />
        <div><h4>No learning in progress</h4><p>Start a resource below to pick up here later.</p></div>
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
              {[resource.provider, resource.skill, resource.status, resource.saved && 'Saved'].filter(Boolean).join(' · ')}
            </p>
          </div>
          <div className="continue-learning-actions">
            <ResourceLink
              resource={resource}
              onAction={onAction}
              pending={pendingIds.has(resource.id)}
              className="button button--primary button--small"
            >
              Continue learning
            </ResourceLink>
            <button
              type="button"
              className="button button--secondary button--small"
              disabled={pendingIds.has(resource.id)}
              onClick={() => onAction(resource.id, 'complete')}
            >
              <Check aria-hidden="true" /> Mark complete
            </button>
          </div>
        </article>
      ))}
    </div>
  )
}

export function SavedResources({ resources, onAction, pendingIds }) {
  if (!resources.length)
    return (
      <div className="learning-inline-empty">
        <Bookmark aria-hidden="true" />
        <div><h4>No saved resources</h4><p>Bookmark a resource to find it here later.</p></div>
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
              pending={pendingIds.has(resource.id)}
              className="button button--primary button--small"
            >
              {resource.status === 'Not Started' ? 'Start Learning' : 'Open'}
            </ResourceLink>
            <button
              type="button"
              className="button button--secondary button--small"
              disabled={pendingIds.has(resource.id)}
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

function FilterField({ field, value, onChange }) {
  const [key, label, options] = field
  return (
    <label className="learning-filter">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(key, event.target.value)}>
        {options.map((option) => <option key={option}>{option}</option>)}
      </select>
    </label>
  )
}

export function LearningFilters({
  filters, resources, activeFilterCount, onUpdate, onApply, onClear, resultCount,
}) {
  const dialog = useRef(null)
  const trigger = useRef(null)
  const search = useRef(null)
  const backdropPress = useRef(false)
  const [draft, setDraft] = useState(null)
  const skills = [...new Set(resources.flatMap((resource) => resource.skills))].sort()
  const fields = [
    ['category', 'Resource type', ['All Resources', 'Videos', 'One-shot videos', 'Playlists', 'Courses']],
    ['difficulty', 'Difficulty', ['All Levels', 'Beginner', 'Intermediate', 'Advanced']],
    ['skill', 'Skill', ['All Skills', ...skills]],
    ['status', 'Learning status', ['All', 'Not Started', 'In Progress', 'Completed', 'Saved']],
    ['cost', 'Cost', ['All', 'Free', 'Paid']],
  ]
  const panelCount = fields.filter(([key]) => filters[key] !== defaultLearningFilters[key]).length

  function selectionFrom(values) {
    return Object.fromEntries(fields.map(([key]) => [key, values[key]]))
  }

  function openFilters() {
    search.current?.blur()
    setDraft(selectionFrom(filters))
    dialog.current.showModal()
  }

  function closeFilters() {
    setDraft(null)
    // The trigger may become hidden if the student rotates or expands the viewport.
    if (trigger.current?.getClientRects().length) trigger.current.focus({ preventScroll: true })
    else search.current?.focus({ preventScroll: true })
  }

  return (
    <div className="learning-toolbar" role="search" aria-label="Find learning resources">
      <div className="learning-toolbar-top">
        <label className="learning-search">
          <Search aria-hidden="true" />
          <span className="sr-only">Search resources by title, skill or provider</span>
          <input
            ref={search}
            type="search"
            value={filters.query}
            onChange={(event) => onUpdate('query', event.target.value)}
            placeholder="Search resources"
          />
        </label>
        <button
          ref={trigger}
          className="button button--secondary learning-filter-trigger"
          type="button"
          aria-haspopup="dialog"
          aria-controls="learning-filter-dialog"
          onClick={openFilters}
        >
          <Filter aria-hidden="true" />
          Filters{panelCount > 0 && <span className="learning-filter-count">{panelCount}</span>}
        </button>
        <FilterField field={['sort', 'Sort by', ['Recommended', 'Title A–Z']]} value={filters.sort} onChange={onUpdate} />
      </div>

      <div className="learning-filter-inline" aria-label="Resource filters" role="group">
        {fields.map((field) => (
          <FilterField key={field[0]} field={field} value={filters[field[0]]} onChange={onUpdate} />
        ))}
      </div>

      <div className="learning-toolbar-meta">
        <p role="status">{resultCount} {resultCount === 1 ? 'result' : 'results'}</p>
        {activeFilterCount > 0 && (
          <button type="button" className="learning-clear-filters" onClick={onClear}>
            <X aria-hidden="true" /> Clear filters
          </button>
        )}
      </div>

      <dialog
        ref={dialog}
        id="learning-filter-dialog"
        className="learning-filter-dialog"
        aria-labelledby="learning-filters-title"
        onClose={closeFilters}
        onPointerDown={(event) => { backdropPress.current = event.target === event.currentTarget }}
        onClick={(event) => {
          if (backdropPress.current && event.target === event.currentTarget) dialog.current.close()
        }}
      >
        <form onSubmit={(event) => {
          event.preventDefault()
          if (draft) onApply(draft)
          dialog.current.close()
        }}>
          <header>
            <h3 id="learning-filters-title">Filter resources</h3>
            <button type="button" className="learning-dialog-close" aria-label="Close filters" autoFocus onClick={() => dialog.current.close()}>
              <X aria-hidden="true" />
            </button>
          </header>
          <div className="learning-filter-body">
            {fields.map((field) => (
              <FilterField
                key={field[0]}
                field={field}
                value={(draft || filters)[field[0]]}
                onChange={(key, value) => setDraft((current) => ({ ...current, [key]: value }))}
              />
            ))}
          </div>
          <footer>
            <button type="button" className="button button--secondary" onClick={() => setDraft(selectionFrom(defaultLearningFilters))}>
              Reset filters
            </button>
            <button type="submit" className="button button--primary">Apply filters</button>
          </footer>
        </form>
      </dialog>
    </div>
  )
}
