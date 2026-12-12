import { useRef, useState } from 'react'
import { AlertCircle, FileText, RotateCcw, UploadCloud, X } from 'lucide-react'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import { useResumeAnalysis } from '../hooks/useResumeAnalysis.js'
import {
  formatFileSize,
  MAX_RESUME_BYTES,
  validateResumeFile,
} from '../utils/resumeValidation.js'
import { ResumeResults } from '../components/resume/ResumeResults.jsx'

const uploadsEnabled = import.meta.env.VITE_ATS_UPLOADS_ENABLED === 'true'

export default function ResumeAnalyzer() {
  const [file, setFile] = useState(null)
  const [validationError, setValidationError] = useState('')
  const [consent, setConsent] = useState(false)
  const { result, error, loading, analyze, reset } = useResumeAnalysis()
  const inputRef = useRef(null)

  function select(files) {
    reset()
    setConsent(false)
    const selected = files?.[0]
    const issue = validateResumeFile(selected, files)
    setFile(issue ? null : selected)
    setValidationError(issue)
  }

  function clear() {
    reset()
    setFile(null)
    setConsent(false)
    setValidationError('')
    if (inputRef.current) inputRef.current.value = ''
  }

  function submit(event) {
    event.preventDefault()
    if (
      !uploadsEnabled ||
      !file ||
      !consent ||
      loading ||
      validateResumeFile(file)
    )
      return
    analyze(file)
  }

  return (
    <StudentLayout title="Resume Analyzer">
      <div className="resume-page ats-page">
        <PageHeader
          eyebrow="Your workspace"
          title="Resume Analyzer"
          description="Analyze your resume, check your ATS score and discover areas for improvement."
        />
        <SectionCard title="Upload your resume">
          <form onSubmit={submit}>
            <div
              className="ats-dropzone"
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault()
                if (!loading) select(event.dataTransfer.files)
              }}
            >
              <UploadCloud aria-hidden="true" />
              <strong>Drag and drop your resume here</strong>
              <label
                className="button button--secondary button--small"
                htmlFor="ats-resume-file"
              >
                Choose a file
              </label>
              <input
                id="ats-resume-file"
                ref={inputRef}
                type="file"
                aria-label="Choose a PDF or DOCX resume"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                disabled={loading}
                onChange={(event) => select(event.target.files)}
              />
              <small>PDF or DOCX, up to {MAX_RESUME_BYTES / 1000000} MB</small>
            </div>
            {file && (
              <div className="ats-selected">
                <FileText aria-hidden="true" />
                <span>
                  <strong>{file.name}</strong>
                  <small>{formatFileSize(file.size)}</small>
                </span>
                <button
                  type="button"
                  onClick={clear}
                  aria-label="Remove selected resume"
                >
                  <X aria-hidden="true" />
                </button>
              </div>
            )}
            {validationError && (
              <p role="alert" className="ats-alert">
                <AlertCircle aria-hidden="true" />
                {validationError}
              </p>
            )}
            <p className="ats-privacy">
              Your resume will be sent to ATS CV Maker, an external analysis
              service. Maverick Skills does not store your uploaded resume or
              analysis results.
            </p>
            <label className="ats-consent">
              <input
                type="checkbox"
                checked={consent}
                onChange={(event) => setConsent(event.target.checked)}
                disabled={!file || loading}
              />
              <span>
                I consent to sending this resume to ATS CV Maker for analysis.
              </span>
            </label>
            {!uploadsEnabled && (
              <p role="status" className="ats-alert">
                External uploads are awaiting verification of the provider’s
                production CORS and data retention practices.
              </p>
            )}
            <div className="ats-actions">
              <button
                className="button"
                type="submit"
                disabled={!uploadsEnabled || !file || !consent || loading}
              >
                {loading ? 'Analyzing resume…' : 'Analyze Resume'}
              </button>
              {loading && (
                <button
                  className="button button--secondary"
                  type="button"
                  onClick={clear}
                >
                  Cancel
                </button>
              )}
              {(result || error) && (
                <button
                  className="button button--secondary"
                  type="button"
                  onClick={clear}
                >
                  <RotateCcw aria-hidden="true" /> Analyze another resume
                </button>
              )}
            </div>
          </form>
        </SectionCard>
        {loading && (
          <SectionCard title="Analyzing your resume">
            <p role="status">
              The service is reading your resume and checking ATS readiness.
              This can take a moment.
            </p>
          </SectionCard>
        )}
        {error && (
          <SectionCard title="Analysis unavailable">
            <p role="alert" className="ats-alert">
              {error}
            </p>
            <button
              type="button"
              className="button button--secondary"
              onClick={() => analyze(file)}
              disabled={!file || !consent || !uploadsEnabled}
            >
              Try again
            </button>
          </SectionCard>
        )}
        {result && <ResumeResults result={result} file={file} />}
      </div>
    </StudentLayout>
  )
}
