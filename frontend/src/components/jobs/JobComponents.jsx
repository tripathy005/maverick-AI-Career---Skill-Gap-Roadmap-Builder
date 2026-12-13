import { useState } from 'react'
import {
  Bookmark,
  BriefcaseBusiness,
  Check,
  ExternalLink,
  Filter,
  MapPin,
  Search,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { getSafeApplicationUrl } from '../../utils/jobUrlValidation.js'
import JobDescription from './JobDescription.jsx'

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

// Company logo from the scraper, falling back to the company's initial if it is missing or fails to load.
function CompanyLogo({ job }) {
  const [failed, setFailed] = useState(false)
  const logo = getSafeApplicationUrl(job.logo)
  return (
    <span className="job-placeholder-logo" aria-hidden="true">
      {logo && !failed ? (
        <img
          className="job-logo-image"
          src={logo}
          alt=""
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
        />
      ) : (
        job.company.slice(0, 1)
      )}
    </span>
  )
}

export function JobCard({ job, saved, onSave, onDetails }) {
  const safeUrl = getSafeApplicationUrl(job.applicationUrl)
  return (
    <article className="job-card">
      <div className="job-card-top">
        <CompanyLogo job={job} />
        <div className="job-card-heading">
          <h3>{job.title}</h3>
          <p>{job.company}</p>
        </div>
        <button
          type="button"
          className={`bookmark-button ${saved ? 'is-saved' : ''}`}
          aria-pressed={saved}
          aria-label={
            saved
              ? `Remove ${job.title} from saved opportunities`
              : `Save ${job.title}`
          }
          onClick={() => onSave(job)}
        >
          {saved ? <Check aria-hidden="true" /> : <Bookmark aria-hidden="true" />}
        </button>
      </div>
      <div className="job-meta">
        {job.type && (
          <span>
            <BriefcaseBusiness aria-hidden="true" /> {job.type}
          </span>
        )}
        <span>
          <MapPin aria-hidden="true" /> {job.location}
        </span>
      </div>
      <JobDescription description={job.description} preview />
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
            title="Application link unavailable"
          >
            Apply unavailable
          </button>
        )}
      </div>
    </article>
  )
}

export function JobDetails({ job, saved, onClose, onSave }) {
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
          <CompanyLogo job={job} />
          <div>
            <p className="eyebrow">
              {job.source ? `From ${job.source}` : 'Job opportunity'} · Posted{' '}
              {job.posted}
            </p>
            <h2 id="job-details-title">{job.title}</h2>
            <p>
              {job.company} · {job.location}
            </p>
          </div>
        </div>
        <div className="job-detail-meta">
          {[job.type, job.arrangement, job.experience, job.salary]
            .filter(Boolean)
            .map((item) => (
              <span key={item}>{item}</span>
            ))}
        </div>
        <JobDescription description={job.description} />
        {job.responsibilities.length > 0 && (
          <DetailList title="Responsibilities" items={job.responsibilities} />
        )}
        {job.qualifications.length > 0 && (
          <DetailList
            title="Required qualifications"
            items={job.qualifications}
          />
        )}
        {job.skills.length > 0 && (
          <div>
            <h3>Skills</h3>
            <div className="job-skills">
              {job.skills.map((skill) => (
                <span key={skill}>{skill}</span>
              ))}
            </div>
          </div>
        )}
        <SkillMatch job={job} />
        {getSafeApplicationUrl(job.sourceUrl) && (
          <p className="job-source-note">
            <a
              href={getSafeApplicationUrl(job.sourceUrl)}
              target="_blank"
              rel="noopener noreferrer"
            >
              View the original posting{job.source ? ` on ${job.source}` : ''}{' '}
              <ExternalLink aria-hidden="true" />
            </a>
          </p>
        )}
        <div className="dialog-actions">
          <button
            type="button"
            className={`button button--secondary button--small ${saved ? 'job-save-button--saved' : ''}`}
            aria-pressed={saved}
            aria-describedby="job-bookmark-scope"
            onClick={() => onSave(job)}
          >
            {saved ? (
              <Check aria-hidden="true" />
            ) : (
              <Bookmark aria-hidden="true" />
            )}{' '}
            {saved ? 'Saved Opportunity' : 'Save Opportunity'}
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
        <p className="job-bookmark-scope" id="job-bookmark-scope">
          Bookmarks are kept for this tab session.
        </p>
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
// Real comparison from the backend: skills the job asks for that are (or are not) in the student's profile.
function SkillMatch({ job }) {
  const matched = job.matched_skills || []
  const missing = job.skills_not_listed_in_profile || []
  if (!matched.length && !missing.length) return null
  return (
    <section className="job-skill-match">
      <div>
        <h3>Your skills for this job</h3>
        <small>Based on the skills in your profile</small>
      </div>
      <div className="skill-match-grid">
        {matched.map((skill) => (
          <span key={`have-${skill}`} className="is-demonstrated">
            In your profile · {skill}
          </span>
        ))}
        {missing.map((skill) => (
          <span key={`gap-${skill}`} className="needs-improvement">
            Not in your profile · {skill}
          </span>
        ))}
      </div>
      {missing.length > 0 && (
        <div className="job-skill-links">
          <Link to="/learning">Explore learning resources</Link>
          <Link to="/assessments">Practice assessments</Link>
        </div>
      )}
    </section>
  )
}

export function JobsEmpty({ saved = false, noJobs = false, onClear }) {
  if (noJobs) {
    // Jobs are collected only for the student's own role, so there is nothing to broaden or clear.
    return (
      <div className="job-empty-state">
        <BriefcaseBusiness aria-hidden="true" />
        <h3>No jobs</h3>
      </div>
    )
  }
  return (
    <div className="job-empty-state">
      <BriefcaseBusiness aria-hidden="true" />
      <h3>
        {saved ? 'No saved opportunities yet' : 'No matching opportunities'}
      </h3>
      <p>
        {saved
          ? 'Save an opportunity while exploring to find it here during this session.'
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
