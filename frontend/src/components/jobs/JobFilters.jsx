import { useId, useRef, useState } from 'react'
import { SlidersHorizontal, X } from 'lucide-react'
import { FilterField, FilterSearch, FilterSheet } from '../common/FilterControls.jsx'
import { jobFilterDefaults } from '../../hooks/useJobFilters.js'

const categories = [
  'All Opportunities',
  'Recommended for You',
  'Full-time Jobs',
  'Internships',
  'Part-time Jobs',
  'Saved Opportunities',
]

const shortCategoryLabels = {
  'All Opportunities': 'All jobs',
  'Recommended for You': 'For you',
  'Full-time Jobs': 'Full-time',
  'Part-time Jobs': 'Part-time',
  'Saved Opportunities': 'Saved jobs',
}

const sortLabels = { Recommended: 'Relevance', 'Most Recent': 'Most recent', 'Highest Skill Match': 'Skill match', 'Job Title A–Z': 'Title A–Z' }

const sortField = ['sort', 'Sort by', ['Recommended', 'Most Recent', 'Highest Skill Match', 'Job Title A–Z']]

function recordOptions(records, key, applied, draft) {
  return [...new Set([...records.map((job) => job[key]), applied, draft])]
    .filter((value) => value && value !== jobFilterDefaults[key])
    .sort((a, b) => a.localeCompare(b))
}

export default function JobFilters({
  filters, category, count, records, searchRef, onUpdate, onApply, onCategory, onClear,
}) {
  const dialog = useRef(null)
  const trigger = useRef(null)
  const categoryTabs = useRef(null)
  const dialogId = useId()
  const [draft, setDraft] = useState(null)
  const fields = [
    ['type', 'Employment type', ['All Types', 'Full-time', 'Internship', 'Part-time', 'Contract']],
    ['arrangement', 'Work arrangement', ['All Arrangements', 'Remote', 'Hybrid', 'On-site']],
    ['experience', 'Experience', ['All Experience', 'Fresher', 'Entry Level', 'Internship', 'Experienced']],
    ['domain', 'Domain', ['All Domains', ...recordOptions(records, 'domain', filters.domain, draft?.domain)]],
    ['location', 'Location', ['All Locations', ...recordOptions(records, 'location', filters.location, draft?.location)]],
  ]
  const applied = fields.filter(([key]) => filters[key] !== jobFilterDefaults[key])
  const canClear = Boolean(filters.query || applied.length || filters.sort !== jobFilterDefaults.sort)

  function selectionFrom(values) {
    return Object.fromEntries(fields.map(([key]) => [key, values[key]]))
  }

  function openFilters() {
    searchRef.current?.blur()
    setDraft(selectionFrom(filters))
    dialog.current.showModal()
  }

  function closeFilters() {
    setDraft(null)
    const target = trigger.current?.getClientRects().length ? trigger.current : searchRef.current
    target?.focus({ preventScroll: true })
  }

  function navigateCategory(event, index) {
    const next = {
      ArrowLeft: (index + categories.length - 1) % categories.length,
      ArrowRight: (index + 1) % categories.length,
      Home: 0,
      End: categories.length - 1,
    }[event.key]
    if (next === undefined) return
    event.preventDefault()
    onCategory(categories[next])
    categoryTabs.current.children[next].focus()
  }

  return (
    <div className="job-toolbar">
      <div className="job-tabs" ref={categoryTabs} role="tablist" aria-label="Opportunity categories">
        {categories.map((tab, index) => (
          <button key={tab} type="button" role="tab" aria-selected={category === tab}
            tabIndex={category === tab ? 0 : -1} aria-controls="job-results"
            onKeyDown={(event) => navigateCategory(event, index)} onClick={() => onCategory(tab)}>
            {tab}
          </button>
        ))}
      </div>
      <div className="job-toolbar-top" role="search" aria-label="Find opportunities">
        <div className="job-toolbar-primary">
          <FilterSearch inputRef={searchRef} label="Search by title, company, skill or location"
            placeholder="Search jobs" value={filters.query} onChange={(value) => onUpdate('query', value)} />
          <button ref={trigger} type="button" className="button button--secondary job-filter-trigger"
            aria-haspopup="dialog" aria-controls={dialogId} onClick={openFilters}>
            <SlidersHorizontal aria-hidden="true" /> Filters
            {applied.length > 0 && <span className="job-filter-count">{applied.length}</span>}
          </button>
        </div>
        <div className="job-toolbar-secondary">
          <div className="job-category-control">
            <FilterField field={['category', 'Category', categories]} value={category} optionLabels={shortCategoryLabels}
              onChange={(_, value) => onCategory(value)} />
          </div>
          <FilterField field={sortField} value={filters.sort} onChange={onUpdate} optionLabels={sortLabels} />
        </div>
      </div>

      <div className="job-filter-inline" role="group" aria-label="Opportunity filters">
        {fields.map((field) => <FilterField key={field[0]} field={field} value={filters[field[0]]} onChange={onUpdate} />)}
      </div>

      {applied.length > 0 && (
        <ul className="job-applied-filters" role="list" aria-label="Applied filters">
          {applied.map(([key, label]) => (
            <li key={key}>
              <button type="button" aria-label={`Remove ${filters[key]} ${label.toLowerCase()} filter`}
                onClick={() => onUpdate(key, jobFilterDefaults[key])}>
                {filters[key]} <X aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className="job-toolbar-status">
        <p role="status">{count} {count === 1 ? 'opportunity' : 'opportunities'}</p>
        {canClear && <button type="button" className="job-clear-filters" onClick={onClear}>Clear filters</button>}
      </div>

      <FilterSheet id={dialogId} dialogRef={dialog} title="Filter opportunities" onClose={closeFilters}
        onApply={() => { if (draft) onApply(draft) }}
        onReset={() => setDraft(selectionFrom(jobFilterDefaults))}>
        {fields.map((field) => (
          <FilterField key={field[0]} field={field} value={(draft ?? filters)[field[0]]}
            onChange={(key, value) => setDraft((current) => ({ ...current, [key]: value }))} />
        ))}
      </FilterSheet>
    </div>
  )
}
