import {
  Bookmark,
  BriefcaseBusiness,
  Check,
  Clock3,
  ExternalLink,
  Filter,
  MapPin,
  Search,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { getSafeApplicationUrl } from '../../utils/jobUrlValidation.js'

export function JobStatCard({
  icon: Icon,
  label,
  value,
  detail,
  tone = 'blue',
}) {
  return (
    <article className="job-stat-card">
      <span className={`job-stat-icon job-stat-icon--${tone}`}>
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

export function JobFilters({
  filters,
  category,
  count,
  activeFilterCount,
  onUpdate,
  onCategory,
  onClear,
}) {
  const tabs = [
    'All Opportunities',
    'Recommended for You',
    'Full-time Jobs',
    'Internships',
    'Part-time Jobs',
    'Saved Opportunities',
  ]
  return (
    <div className="job-filter-panel">
      <div
        className="job-tabs"
        role="tablist"
        aria-label="Opportunity categories"
      >
        {tabs.map((tab) => (
          <button
            key={tab}
            type="button"
            role="tab"
            aria-selected={category === tab}
            className={category === tab ? 'is-active' : ''}
            onClick={() => onCategory(tab)}
          >
            {tab}
          </button>
        ))}
      </div>
      <div className="job-filter-controls">
        <div className="job-search">
          <Search aria-hidden="true" />
          <label className="sr-only" htmlFor="job-search">
            Search opportunities
          </label>
          <input
            id="job-search"
            value={filters.query}
            onChange={(event) => onUpdate('query', event.target.value)}
            placeholder="Search title, company, skill or location"
          />
        </div>
        <Select
          label="Employment type"
          value={filters.type}
          onChange={(value) => onUpdate('type', value)}
          options={[
            'All Types',
            'Full-time',
            'Internship',
            'Part-time',
            'Contract',
          ]}
        />
        <Select
          label="Work arrangement"
          value={filters.arrangement}
          onChange={(value) => onUpdate('arrangement', value)}
          options={['All Arrangements', 'Remote', 'Hybrid', 'On-site']}
        />
        <Select
          label="Experience"
          value={filters.experience}
          onChange={(value) => onUpdate('experience', value)}
          options={[
            'All Experience',
            'Fresher',
            'Entry Level',
            'Internship',
            'Experienced',
          ]}
        />
        <Select
          label="Domain"
          value={filters.domain}
          onChange={(value) => onUpdate('domain', value)}
          options={[
            'All Domains',
            'Software Development',
            'Frontend Development',
            'Backend Development',
            'Full Stack Development',
            'Data Science',
            'Artificial Intelligence',
            'Cybersecurity',
            'Cloud Computing',
            'UI/UX Design',
          ]}
        />
        <Select
          label="Location"
          value={filters.location}
          onChange={(value) => onUpdate('location', value)}
          options={[
            'All Locations',
            'Bengaluru',
            'Hyderabad',
            'Pune',
            'Bhubaneswar',
            'Delhi NCR',
            'Mumbai',
            'Remote',
          ]}
        />
        <Select
          label="Sort by"
          value={filters.sort}
          onChange={(value) => onUpdate('sort', value)}
          options={[
            'Recommended',
            'Most Recent',
            'Highest Skill Match',
            'Job Title A–Z',
          ]}
        />
        {(activeFilterCount > 0 || category !== 'All Opportunities') && (
          <button type="button" className="clear-filters" onClick={onClear}>
            <X aria-hidden="true" /> Clear filters
          </button>
        )}
      </div>
      <p className="job-result-count">
        <Filter aria-hidden="true" /> {count} opportunity record
        {count === 1 ? '' : 's'}
      </p>
    </div>
  )
}
function Select({ label, value, onChange, options }) {
  return (
    <label className="job-select">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => (
          <option key={option}>{option}</option>
        ))}
      </select>
    </label>
  )
}

export function JobCard({ job, onSave, onDetails }) {
  const safeUrl = getSafeApplicationUrl(job.applicationUrl)
  return (
    <article className="job-card">
      <div className="job-card-top">
        <span className="job-placeholder-logo" aria-hidden="true">
          {job.company.slice(0, 1)}
        </span>
        <div className="job-card-heading">
          <h3>{job.title}</h3>
          <p>{job.company}</p>
        </div>
        <button
          type="button"
          className={`bookmark-button ${job.saved ? 'is-saved' : ''}`}
          aria-pressed={job.saved}
          aria-label={
            job.saved
              ? `Remove ${job.title} from saved opportunities`
              : `Save ${job.title}`
          }
          onClick={() => onSave(job.id)}
        >
          <Bookmark aria-hidden="true" />
        </button>
      </div>
      <div className="job-meta">
        <span>
          <BriefcaseBusiness aria-hidden="true" /> {job.type}
        </span>
        <span>
          <MapPin aria-hidden="true" /> {job.location} · {job.arrangement}
        </span>
        <span>{job.experience}</span>
      </div>
      <div className="job-skills">
        {job.skills.map((skill) => (
          <span key={skill}>{skill}</span>
        ))}
      </div>
      <p className="job-description">{job.description}</p>
      <div className="job-card-footer">
        <div>
          <strong>{job.salary || 'Compensation unavailable'}</strong>
          <small>
            <Clock3 aria-hidden="true" /> {job.posted}
          </small>
        </div>
        {job.match !== null && (
          <span className="job-match">{job.match}% illustrative match</span>
        )}
      </div>
      <div className="job-card-actions">
        <button
          type="button"
          className="button button--secondary button--small"
          onClick={() => onDetails(job)}
        >
          View Details
        </button>
        {safeUrl ? (
          <a
            className="button button--primary button--small"
            href={safeUrl}
            target="_blank"
            rel="noopener noreferrer"
          >
            Apply Now <ExternalLink aria-hidden="true" />
          </a>
        ) : (
          <button
            type="button"
            className="button button--primary button--small"
            disabled
            title="Application link unavailable in development preview"
          >
            Apply unavailable
          </button>
        )}
      </div>
    </article>
  )
}

export function JobDetails({ job, onClose, onSave }) {
  const safeUrl = getSafeApplicationUrl(job.applicationUrl)
  return (
    <div className="job-dialog-backdrop">
      <section
        className="job-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="job-details-title"
      >
        <button
          type="button"
          className="dialog-close"
          aria-label="Close opportunity details"
          onClick={onClose}
        >
          <X aria-hidden="true" />
        </button>
        <div className="job-dialog-heading">
          <span className="job-placeholder-logo" aria-hidden="true">
            {job.company.slice(0, 1)}
          </span>
          <div>
            <p className="eyebrow">
              Development preview · fictional opportunity
            </p>
            <h2 id="job-details-title">{job.title}</h2>
            <p>
              {job.company} · {job.location}
            </p>
          </div>
        </div>
        <div className="job-detail-meta">
          <span>{job.type}</span>
          <span>{job.arrangement}</span>
          <span>{job.experience}</span>
          <span>{job.salary || 'Compensation unavailable'}</span>
        </div>
        <p>{job.description}</p>
        <DetailList title="Responsibilities" items={job.responsibilities} />
        <DetailList
          title="Required qualifications"
          items={job.qualifications}
        />
        <div>
          <h3>Technical skills</h3>
          <div className="job-skills">
            {job.skills.map((skill) => (
              <span key={skill}>{skill}</span>
            ))}
          </div>
        </div>
        <SkillMatch job={job} />
        <p className="job-source-note">
          Original source and application URL are unavailable for this fictional
          preview.
        </p>
        <div className="dialog-actions">
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={() => onSave(job.id)}
          >
            {job.saved ? (
              <Check aria-hidden="true" />
            ) : (
              <Bookmark aria-hidden="true" />
            )}{' '}
            {job.saved ? 'Saved' : 'Save Opportunity'}
          </button>
          {safeUrl ? (
            <a
              className="button button--primary button--small"
              href={safeUrl}
              target="_blank"
              rel="noopener noreferrer"
            >
              Apply Now <ExternalLink aria-hidden="true" />
            </a>
          ) : (
            <button
              type="button"
              className="button button--primary button--small"
              disabled
            >
              Apply unavailable
            </button>
          )}
        </div>
      </section>
    </div>
  )
}
function DetailList({ title, items }) {
  return (
    <div className="job-detail-list">
      <h3>{title}</h3>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  )
}
function SkillMatch({ job }) {
  return (
    <section className="job-skill-match">
      <div>
        <h3>Skill matching preview</h3>
        <small>
          Illustrative only · self-reported skills are not verified proficiency
        </small>
      </div>
      {job.match === null ? (
        <p>
          Skill match information is unavailable until backend assessment data
          is connected.
        </p>
      ) : (
        <>
          <strong>{job.match}% illustrative match</strong>
          <div className="skill-match-grid">
            {job.skills.map((skill, index) => (
              <span
                key={skill}
                className={index < 3 ? 'is-demonstrated' : 'needs-improvement'}
              >
                {index < 3 ? 'Demonstrated' : 'Needs improvement'} · {skill}
              </span>
            ))}
          </div>
          <div className="job-skill-links">
            <Link to="/learning">Explore learning resources</Link>
            <Link to="/assessments">Practice assessments</Link>
          </div>
        </>
      )}
    </section>
  )
}

export function JobsEmpty({ saved = false, onClear }) {
  return (
    <div className="job-empty-state">
      <BriefcaseBusiness aria-hidden="true" />
      <h3>
        {saved ? 'No saved opportunities yet' : 'No matching opportunities'}
      </h3>
      <p>
        {saved
          ? 'Save an opportunity while exploring to find it here. Bookmarks remain in memory in this preview.'
          : 'Try a broader search or clear one or more filters.'}
      </p>
      {!saved && (
        <button
          type="button"
          className="button button--secondary button--small"
          onClick={onClear}
        >
          Clear filters
        </button>
      )}
    </div>
  )
}
