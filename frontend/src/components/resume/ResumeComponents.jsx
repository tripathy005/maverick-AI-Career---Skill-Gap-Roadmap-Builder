import {
  AlertCircle,
  BarChart3,
  Check,
  FileText,
  LockKeyhole,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  formatFileSize,
  MAX_RESUME_BYTES,
  validateResumeFile,
} from '../../utils/resumeValidation.js'

export function ResumeUpload({
  file,
  error,
  onSelect,
  onRemove,
  disabled = false,
}) {
  function handleFiles(files) {
    const selected = files?.[0]
    const validationError = validateResumeFile(selected, files)
    onSelect(validationError ? null : selected, validationError)
  }
  return (
    <section className={`resume-upload ${disabled ? 'is-disabled' : ''}`}>
      <div className="resume-upload-heading">
        <div>
          <p className="card-eyebrow">Optional local preview</p>
          <h3>Choose a resume to preview</h3>
          <p>
            Your file stays in memory and is not uploaded, parsed or stored in
            this development interface.
          </p>
        </div>
        <Upload aria-hidden="true" />
      </div>
      <label
        className="resume-dropzone"
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault()
          if (!disabled) handleFiles(event.dataTransfer.files)
        }}
      >
        <FileText aria-hidden="true" />
        <strong>
          {disabled
            ? 'Resume upload will be enabled after backend integration'
            : 'Drag and drop a PDF or DOCX here'}
        </strong>
        <span>or</span>
        <span className="button button--secondary button--small">
          Browse Files
        </span>
        <input
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          disabled={disabled}
          onChange={(event) => {
            handleFiles(event.target.files)
            event.target.value = ''
          }}
        />
      </label>
      <p className="resume-guidance">
        PDF or DOCX · maximum {MAX_RESUME_BYTES / (1024 * 1024)} MB · frontend
        checks are for usability only
      </p>
      {error && (
        <p className="resume-validation-error" role="alert">
          <AlertCircle aria-hidden="true" /> {error}
        </p>
      )}
      {file && (
        <div className="selected-resume">
          <FileText aria-hidden="true" />
          <div>
            <strong>{file.name}</strong>
            <small>
              {formatFileSize(file.size)} · local file selected, not uploaded
            </small>
          </div>
          <button
            type="button"
            aria-label="Remove selected resume"
            onClick={onRemove}
          >
            <X aria-hidden="true" />
          </button>
        </div>
      )}
    </section>
  )
}

export function ResumeStatCard({
  icon: Icon,
  label,
  value,
  detail,
  tone = 'blue',
}) {
  return (
    <article className="resume-stat-card">
      <span className={`resume-stat-icon resume-stat-icon--${tone}`}>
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

export function ResumeRecordCard({ record, onDelete }) {
  return (
    <section className="resume-record">
      <div className="resume-record-icon">
        <FileText aria-hidden="true" />
      </div>
      <div className="resume-record-main">
        <div>
          <p className="card-eyebrow">My Resume · fictional preview record</p>
          <h3>{record.filename}</h3>
        </div>
        <span className="resume-status">{record.status}</span>
        <div className="resume-record-meta">
          <span>{record.format}</span>
          <span>{record.size}</span>
          <span>Added {record.uploaded}</span>
          <span>Analyzed {record.analyzed}</span>
        </div>
      </div>
      <div className="resume-record-actions">
        <button
          type="button"
          className="button button--secondary button--small"
          disabled
          title="Download will require an authorized backend endpoint"
        >
          Download unavailable
        </button>
        <button
          type="button"
          className="icon-action"
          aria-label="Delete fictional resume preview"
          onClick={onDelete}
        >
          <Trash2 aria-hidden="true" />
        </button>
      </div>
    </section>
  )
}

export function ResumeAnalysisStats({ analysis }) {
  return (
    <section className="resume-stats-grid">
      <ResumeStatCard
        icon={BarChart3}
        label="ATS compatibility"
        value={`${analysis.ats}%`}
        detail="Illustrative estimate"
      />
      <ResumeStatCard
        icon={Check}
        label="Role alignment"
        value={`${analysis.alignment}%`}
        detail="Not a hiring probability"
        tone="orange"
      />
      <ResumeStatCard
        icon={FileText}
        label="Skills identified"
        value={analysis.skillsIdentified}
        detail="Document-derived only"
      />
      <ResumeStatCard
        icon={LockKeyhole}
        label="Suggested skills"
        value={analysis.suggestedSkills}
        detail="Not verified gaps"
        tone="orange"
      />
    </section>
  )
}

export function ResumeQuality({ analysis }) {
  return (
    <section className="resume-quality">
      <div className="resume-section-heading">
        <div>
          <p className="card-eyebrow">Illustrative analysis</p>
          <h3>Resume quality breakdown</h3>
        </div>
        <span className="resume-analysis-label">Preview only</span>
      </div>
      {analysis.quality.map(([label, value]) => (
        <div className="resume-quality-row" key={label}>
          <div>
            <span>{label}</span>
            <strong>{value}%</strong>
          </div>
          <div
            className="portal-progress"
            role="progressbar"
            aria-label={`${label} illustrative score`}
            aria-valuenow={value}
            aria-valuemin="0"
            aria-valuemax="100"
          >
            <span
              className="portal-progress-fill portal-progress-fill--blue"
              style={{ width: `${value}%` }}
            />
          </div>
        </div>
      ))}
    </section>
  )
}

export function ResumeSections({ sections }) {
  return (
    <section className="resume-sections">
      <div className="resume-section-heading">
        <div>
          <p className="card-eyebrow">Document structure</p>
          <h3>Section analysis</h3>
        </div>
      </div>
      <div className="resume-section-list">
        {sections.map((section) => (
          <article key={section.name}>
            <div className="resume-section-top">
              <h4>{section.name}</h4>
              <span
                className={`resume-section-status resume-section-status--${section.status.toLowerCase().replaceAll(' ', '-')}`}
              >
                {section.status}
              </span>
            </div>
            <p>{section.feedback}</p>
            <small>{section.suggestion}</small>
          </article>
        ))}
      </div>
    </section>
  )
}

export function ResumeSkills({ analysis }) {
  return (
    <section className="resume-skills">
      <div className="resume-section-heading">
        <div>
          <p className="card-eyebrow">Document-derived information</p>
          <h3>Skills identified</h3>
        </div>
      </div>
      <p className="resume-disclaimer">
        These are self-declared or extracted terms. They do not increase
        verified proficiency, assessment scores or roadmap progress.
      </p>
      <h4>Technical skills</h4>
      <div className="resume-chip-list">
        {analysis.technicalSkills.map((skill) => (
          <span key={skill}>{skill}</span>
        ))}
      </div>
      <h4>Soft skills</h4>
      <div className="resume-chip-list">
        {analysis.softSkills.map((skill) => (
          <span key={skill}>{skill}</span>
        ))}
      </div>
      <h4>Suggested keywords to consider</h4>
      <div className="resume-chip-list resume-chip-list--accent">
        {analysis.suggestedKeywordList.map((skill) => (
          <span key={skill}>{skill}</span>
        ))}
      </div>
    </section>
  )
}

export function ResumeComparison({ analysis }) {
  return (
    <section className="resume-comparison">
      <div className="resume-section-heading">
        <div>
          <p className="card-eyebrow">Target role comparison</p>
          <h3>{analysis.role}</h3>
        </div>
        <span className="resume-analysis-label">Illustrative only</span>
      </div>
      <p className="resume-disclaimer">
        Mentioned skills are not verified skills. Unknown information is not
        treated as a missing skill.
      </p>
      <div className="resume-comparison-list">
        {analysis.comparison.map(([skill, source, state]) => (
          <div key={skill}>
            <strong>{skill}</strong>
            <span>{source}</span>
            <small>{state}</small>
          </div>
        ))}
      </div>
      <div className="resume-link-actions">
        <Link to="/learning" className="button button--secondary button--small">
          Explore Learning Hub
        </Link>
        <Link
          to="/assessments"
          className="button button--secondary button--small"
        >
          Practice Assessments
        </Link>
      </div>
    </section>
  )
}

export function DeleteResumeDialog({ onCancel, onConfirm }) {
  return (
    <div className="resume-dialog-backdrop">
      <section
        className="resume-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-resume-title"
      >
        <button
          type="button"
          className="dialog-close"
          aria-label="Close delete confirmation"
          onClick={onCancel}
        >
          <X aria-hidden="true" />
        </button>
        <h2 id="delete-resume-title">
          Are you sure you want to delete this resume?
        </h2>
        <p>
          This development action removes only the fictional preview record.
          Future backend retention rules will determine the effect on associated
          analysis records.
        </p>
        <div className="dialog-actions">
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            className="button button--primary button--small"
            onClick={onConfirm}
          >
            Delete Preview Record <Trash2 aria-hidden="true" />
          </button>
        </div>
      </section>
    </div>
  )
}
