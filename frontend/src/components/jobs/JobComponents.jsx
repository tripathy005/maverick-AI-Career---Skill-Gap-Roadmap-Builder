import { useEffect, useId, useRef, useState } from 'react'
import {
  Bookmark,
  BriefcaseBusiness,
  Check,
  ExternalLink,
  MapPin,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { getSafeApplicationUrl } from '../../utils/jobUrlValidation.js'
import JobDescription from './JobDescription.jsx'

const cardSkillLimit = 3

export function JobStatCard({ label, value, detail }) {
  return (
    <div className="job-stat-card">
      <dt>{label}</dt>
      <dd>{value}</dd>
      {detail && <dd className="job-stat-note">{detail}</dd>}
    </div>
  )
}

function CompanyLogo({ job }) {
  const [failed, setFailed] = useState(false)
  const logo = getSafeApplicationUrl(job.logo)
  return (
    <span className="job-placeholder-logo" aria-hidden="true">
      {logo && !failed ? (
        <img className="job-logo-image" src={logo} alt="" loading="lazy" referrerPolicy="no-referrer"
          onError={() => setFailed(true)} />
      ) : job.company.slice(0, 1)}
    </span>
  )
}

function JobMeta({ job, detailed = false }) {
  const details = [job.type, job.arrangement, job.experience, ...(detailed ? [job.domain, job.salary] : [])]
  return (
    <ul className="job-meta" role="list">
      <li><MapPin aria-hidden="true" />{job.location}</li>
      {[...new Set(details.filter(Boolean))].map((item) => <li key={item}>{item}</li>)}
    </ul>
  )
}

function SkillTags({ skills, label, more = 0 }) {
  return (
    <ul className="job-skills" role="list" aria-label={label}>
      {skills.map((skill) => <li key={skill}>{skill}</li>)}
      {more > 0 && <li className="job-skill-count">+{more} more</li>}
    </ul>
  )
}

function ApplyAction({ job }) {
  const safeUrl = getSafeApplicationUrl(job.applicationUrl)
  if (!safeUrl) {
    return <button type="button" className="button button--primary button--small" disabled>Apply unavailable</button>
  }
  return (
    <a className="button button--primary button--small" href={safeUrl} target="_blank" rel="noopener noreferrer">
      Apply Now <ExternalLink aria-hidden="true" />
    </a>
  )
}

export function JobCard({ job, saved, onSave, onDetails }) {
  return (
    <article className="job-card">
      <div className="job-card-top">
        <CompanyLogo job={job} />
        <div className="job-card-heading">
          <h3>{job.title}</h3>
          <p>{job.company}</p>
        </div>
        <button type="button" className={`bookmark-button${saved ? ' is-saved' : ''}`}
          aria-pressed={saved} aria-label={saved ? `Remove ${job.title} from saved opportunities` : `Save ${job.title}`}
          onClick={() => onSave(job)}>
          {saved ? <Check aria-hidden="true" /> : <Bookmark aria-hidden="true" />}
        </button>
      </div>
      <JobMeta job={job} />
      {job.skills.length > 0 && (
        <SkillTags skills={job.skills.slice(0, cardSkillLimit)} label="Opportunity skills"
          more={job.skills.length - cardSkillLimit} />
      )}
      <JobDescription description={job.description} preview />
      <div className="job-card-actions">
        <button type="button" className="button button--secondary button--small"
          aria-haspopup="dialog" onClick={(event) => onDetails(job, event.currentTarget)}>
          View Details
        </button>
        <ApplyAction job={job} />
      </div>
    </article>
  )
}

export function JobDetails({ job, saved, onClose, onSave, openerRef, fallbackRef }) {
  const titleId = useId()
  const scopeId = useId()
  const dialog = useRef(null)
  const backdropPress = useRef(false)
  const sourceUrl = getSafeApplicationUrl(job.sourceUrl)

  useEffect(() => {
    const element = dialog.current
    const opener = openerRef.current
    const fallback = fallbackRef.current
    element.showModal()
    return () => {
      element.close()
      const target = opener?.isConnected ? opener : fallback
      if (target?.isConnected) target.focus({ preventScroll: true })
    }
  }, [fallbackRef, openerRef])

  return (
    <dialog ref={dialog} className="job-dialog" aria-labelledby={titleId}
      onCancel={(event) => { event.preventDefault(); onClose() }}
      onPointerDown={(event) => { backdropPress.current = event.target === event.currentTarget }}
      onClick={(event) => {
        if (backdropPress.current && event.target === event.currentTarget) onClose()
      }}>
      <header className="job-dialog-header">
        <div className="job-dialog-heading">
          <CompanyLogo job={job} />
          <div className="job-card-heading">
            <h2 id={titleId}>{job.title}</h2>
            <p>{job.company}</p>
          </div>
        </div>
        <button type="button" className="job-dialog-close" aria-label="Close opportunity details" onClick={onClose}>
          <X aria-hidden="true" />
        </button>
      </header>
      <div className="job-dialog-body">
        <JobMeta job={job} detailed />
        <p className="job-posting-date">{job.source ? `From ${job.source} · ` : ''}Posted {job.posted}</p>
        <JobDescription description={job.description} />
        {job.responsibilities.length > 0 && <DetailList title="Responsibilities" items={job.responsibilities} />}
        {job.qualifications.length > 0 && <DetailList title="Required qualifications" items={job.qualifications} />}
        {job.skills.length > 0 && (
          <section className="job-detail-list">
            <h3>Skills</h3>
            <SkillTags skills={job.skills} label="Opportunity skills" />
          </section>
        )}
        <SkillMatch job={job} />
        {sourceUrl && (
          <p className="job-source-note">
            <a href={sourceUrl} target="_blank" rel="noopener noreferrer">
              View the original posting{job.source ? ` on ${job.source}` : ''} <ExternalLink aria-hidden="true" />
            </a>
          </p>
        )}
      </div>
      <footer className="job-dialog-footer">
        <div className="job-dialog-actions">
          <button type="button" className={`button button--secondary button--small${saved ? ' job-save-button--saved' : ''}`}
            aria-pressed={saved} aria-describedby={scopeId} onClick={() => onSave(job)}>
            {saved ? <Check aria-hidden="true" /> : <Bookmark aria-hidden="true" />}
            {saved ? 'Saved Opportunity' : 'Save Opportunity'}
          </button>
          <ApplyAction job={job} />
        </div>
        <p className="job-bookmark-scope" id={scopeId}>Bookmarks are kept for this tab session.</p>
      </footer>
    </dialog>
  )
}

function DetailList({ title, items }) {
  return (
    <section className="job-detail-list">
      <h3>{title}</h3>
      <ul>{items.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>
  )
}

function SkillMatch({ job }) {
  const matched = job.matched_skills || []
  const missing = job.skills_not_listed_in_profile || []
  if (!matched.length && !missing.length) return null
  return (
    <section className="job-skill-match">
      <h3>Your skills for this job</h3>
      <div className="job-skill-groups">
        {matched.length > 0 && (
          <div className="job-matched-skills">
            <h4>In your profile</h4>
            <SkillTags skills={matched} label="Skills in your profile" />
          </div>
        )}
        {missing.length > 0 && (
          <div>
            <h4>Not listed in your profile</h4>
            <SkillTags skills={missing} label="Skills not listed in your profile" />
          </div>
        )}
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

export function JobsEmpty({ saved, noJobs, onClear }) {
  const title = saved ? 'No saved opportunities yet' : noJobs ? 'No opportunities yet' : 'No matching opportunities'
  const description = saved
    ? 'Save an opening to find it here during this session.'
    : noJobs
      ? 'Search for the latest openings for your target role.'
      : 'Try another search or clear the filters.'
  return (
    <div className="job-empty-state">
      <BriefcaseBusiness aria-hidden="true" />
      <h3>{title}</h3>
      <p>{description}</p>
      {!saved && !noJobs && (
        <button type="button" className="button button--secondary button--small" onClick={onClear}>
          Clear filters
        </button>
      )}
    </div>
  )
}
