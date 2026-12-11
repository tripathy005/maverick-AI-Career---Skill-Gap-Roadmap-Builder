import { useEffect, useState } from 'react'
import { FileText, ShieldCheck } from 'lucide-react'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  ErrorState,
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import ResumeSkeleton from '../components/loading/ResumeSkeleton.jsx'
import {
  DeleteResumeDialog,
  ResumeAnalysisStats,
  ResumeComparison,
  ResumeQuality,
  ResumeRecordCard,
  ResumeSections,
  ResumeSkills,
  ResumeUpload,
} from '../components/resume/ResumeComponents.jsx'
import { getPreviewState } from '../mocks/previewStates.js'
import { useAuth } from '../hooks/useAuth.js'

function NeutralResumeState() {
  const [fileError, setFileError] = useState('')
  const [file, setFile] = useState(null)
  return (
    <>
      <PageHeader
        eyebrow="Student workspace"
        title="Build a resume that moves your career forward."
        description="Understand how your resume aligns with your career goals and discover opportunities to improve."
      />
      <div className="resume-neutral-banner">
        <span>
          <ShieldCheck aria-hidden="true" />
        </span>
        <div>
          <h2>Resume analysis is not connected yet.</h2>
          <p>
            When backend services are available, your resume will be validated,
            stored privately and analyzed through authenticated services.
            Uploading is optional and no file is sent from this preview.
          </p>
        </div>
      </div>
      <ResumeUpload
        file={file}
        error={fileError}
        onSelect={(selected, error) => {
          setFile(selected)
          setFileError(error || '')
        }}
        onRemove={() => {
          setFile(null)
          setFileError('')
        }}
        disabled
      />
      <section className="resume-stats-grid">
        <ResumeAnalysisStats
          analysis={{
            ats: '—',
            alignment: '—',
            skillsIdentified: '—',
            suggestedSkills: '—',
          }}
        />
      </section>
      <SectionCard
        title="Keep your information in your control"
        eyebrow="Privacy guidance"
      >
        <div className="resume-privacy-grid">
          <article>
            <FileText aria-hidden="true" />
            <h3>Optional by design</h3>
            <p>You can use Maverick Skills without uploading a resume.</p>
          </article>
          <article>
            <ShieldCheck aria-hidden="true" />
            <h3>Backend-authoritative</h3>
            <p>
              Validation, ownership, private storage and analysis will be
              controlled by Django.
            </p>
          </article>
        </div>
      </SectionCard>
    </>
  )
}

function ResumePreview({ data }) {
  const [file, setFile] = useState(null)
  const [fileError, setFileError] = useState('')
  const [record, setRecord] = useState(data.resumeRecord)
  const [showDelete, setShowDelete] = useState(false)
  const [role, setRole] = useState(data.resumeAnalysis.role)
  function selectFile(selected, error) {
    setFile(selected)
    setFileError(error || '')
  }
  return (
    <>
      <PageHeader
        eyebrow="Development preview"
        title="Build a resume that moves your career forward."
        description="Understand how your resume aligns with your career goals and discover opportunities to improve."
        action={
          <label className="resume-role-select">
            <span>Preview target role</span>
            <select
              value={role}
              onChange={(event) => setRole(event.target.value)}
            >
              <option>Frontend Developer</option>
              <option>Backend Developer</option>
              <option>Full Stack Developer</option>
              <option>Data Analyst</option>
              <option>AI/ML Engineer</option>
              <option>Cybersecurity Analyst</option>
              <option>Cloud Engineer</option>
              <option>DevOps Engineer</option>
            </select>
          </label>
        }
      />
      <div className="demo-banner">
        <span>Development preview</span> Analysis values and resume metadata are
        fictional. Selected local files stay in memory and are never uploaded or
        read.
      </div>
      <ResumeUpload
        file={file}
        error={fileError}
        onSelect={selectFile}
        onRemove={() => {
          setFile(null)
          setFileError('')
        }}
      />
      <SectionCard
        title="My Resume"
        eyebrow="Fictional preview record"
        action={<span className="card-note">No cloud storage connected</span>}
      >
        {record ? (
          <ResumeRecordCard
            record={record}
            onDelete={() => setShowDelete(true)}
          />
        ) : (
          <div className="resume-deleted-state">
            <FileText aria-hidden="true" />
            <p>
              No preview resume record remains. A future backend will supply
              authoritative resume metadata.
            </p>
          </div>
        )}
      </SectionCard>
      {record && (
        <>
          <ResumeAnalysisStats analysis={data.resumeAnalysis} />
          <div className="resume-analysis-grid">
            <ResumeQuality analysis={data.resumeAnalysis} />
            <ResumeComparison analysis={{ ...data.resumeAnalysis, role }} />
          </div>
          <div className="resume-analysis-grid">
            <ResumeSections sections={data.resumeAnalysis.sections} />
            <ResumeSkills analysis={data.resumeAnalysis} />
          </div>
          <p className="resume-footer-note">
            ATS compatibility is an estimate, not a universal industry standard
            and not a guarantee of interview selection or employment.
          </p>
        </>
      )}
      {showDelete && (
        <DeleteResumeDialog
          onCancel={() => setShowDelete(false)}
          onConfirm={() => {
            setRecord(null)
            setShowDelete(false)
          }}
        />
      )}
    </>
  )
}

export default function Resume() {
  const { user } = useAuth()
  const state = getPreviewState()
  const [data, setData] = useState(null)
  useEffect(() => {
    if (!import.meta.env.DEV || state !== 'existing') return undefined
    let active = true
    const demoModulePath = '/src/mocks/' + 'resume.js'
    import(/* @vite-ignore */ demoModulePath)
      .then((module) => {
        if (active) setData(module)
      })
      .catch(() => {
        if (active) setData({ error: true })
      })
    return () => {
      active = false
    }
  }, [state])
  const identity = {
    name: user?.full_name || 'Student',
    initials: (user?.full_name || 'Student')
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase(),
  }
  let content
  if (state === 'loading' || (state === 'existing' && !data))
    content = <ResumeSkeleton />
  else if (state === 'error' || data?.error)
    content = <ErrorState onRetry={() => window.location.reload()} />
  else if (state === 'empty')
    content = (
      <SectionCard title="Resume Analyzer" eyebrow="Empty state">
        <div className="resume-deleted-state">
          <FileText aria-hidden="true" />
          <h3>No resume analysis available</h3>
          <p>
            Resume analysis will appear after an authorized backend contract is
            available. Uploading remains optional.
          </p>
        </div>
      </SectionCard>
    )
  else if (state === 'existing') content = <ResumePreview data={data} />
  else content = <NeutralResumeState />
  return (
    <StudentLayout title="Resume Analyzer" student={identity} pageState={state}>
      <div className="resume-page">{content}</div>
    </StudentLayout>
  )
}
