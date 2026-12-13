import { useId, useRef, useState } from 'react'
import { FileText } from 'lucide-react'
import { toast } from 'sonner'
import ConfirmationDialog from '../../components/common/ConfirmationDialog.jsx'
import { useStudentResume } from '../../hooks/useStudentResume.js'
import { documentSize } from '../../utils/studentDocuments.js'
import DocumentDropzone from './DocumentDropzone.jsx'
import { errorText } from './fields.js'
import { DOCX_TYPE, PDF_TYPE, validateDocumentResume } from './resumeDocument.js'

const secondary = 'button button--secondary button--small'
const primary = 'button button--primary button--small'
const success = { upload: 'Resume uploaded.', replace: 'Resume replaced.', remove: 'Resume removed.' }

function requestError(error, action) {
  const operation = { replace: 'replacement', remove: 'removal' }[action] ?? action
  if (error.status === 400 && error.fieldErrors?.file) return errorText(error.fieldErrors.file)
  if (error.status === 401) return 'Your session has expired. Sign in and try again.'
  if (error.status === 403) return 'The request was denied. Check your session and try again.'
  if (error.status === 404) return 'The resume is no longer available. Refresh this section and try again.'
  if (error.status === 413) return 'The server rejected the file size. Try a smaller file.'
  if (error.status === 429) return 'Too many requests. Wait a moment and try again.'
  if (action === 'download') return 'We couldn’t prepare the download. Try again for a new link.'
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT' || !error.status) {
    return `We couldn’t confirm the ${operation}. Check your connection and try again.`
  }
  return `We couldn’t confirm the ${operation}. Try again when document storage is available.`
}

export default function ResumeDocuments({ onboarding = false, onBusy }) {
  const { query, save, remove, download } = useStudentResume()
  const id = useId()
  const heading = useRef(null)
  const removeButton = useRef(null)
  const pending = useRef(false)
  const [selected, setSelected] = useState(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [confirmRemoval, setConfirmRemoval] = useState(false)
  const [skipped, setSkipped] = useState(false)
  const resume = query.data
  const title = onboarding ? 'Resume (optional)' : 'Resume'

  function choose(files) {
    if (pending.current || !files.length) return
    const issue = validateDocumentResume(files)
    setError(issue)
    setSelected(issue ? null : files[0])
  }

  function clearSelection() {
    setSelected(null)
    setError('')
  }

  async function run(action, request) {
    if (pending.current) return
    pending.current = true
    setBusy(action)
    onBusy?.(true)
    setError('')
    const id = 'resume-document-action'
    if (action !== 'download') toast.loading('Uploading resume…', { id })
    try {
      await request()
      if (action !== 'download') {
        setSelected(null)
        toast.success(success[action], { id })
      }
    } catch (caught) {
      const message = requestError(caught, action)
      if (caught.status === 400 && caught.fieldErrors?.file) {
        toast.dismiss(id)
        setError(message)
      } else {
        toast.error(message, { id })
      }
      if (caught.status === 404) void query.refetch()
    } finally {
      pending.current = false
      setBusy('')
      onBusy?.(false)
    }
  }

  return (
    <section className={`student-panel student-documents${onboarding ? ' student-documents--onboarding' : ''}`} aria-labelledby={id}>
      <div className="student-document-heading">
        <FileText size={20} aria-hidden="true" />
        <h2 id={id} ref={heading} tabIndex={-1}>{title}</h2>
      </div>
      {skipped ? (
        <div className="student-document-actions">
          <p role="status">You can upload your resume later in My Profile.</p>
          <button type="button" className={secondary} onClick={() => setSkipped(false)}>Add a resume now</button>
        </div>
      ) : (
        <>
          {query.isPending && <p role="status">Checking for a saved resume…</p>}
          {query.isError && (
            <div className="student-document-actions">
              <p role="alert">We couldn’t load your resume information.</p>
              <button type="button" className={secondary} onClick={() => query.refetch()} disabled={query.isFetching}>Retry</button>
            </div>
          )}
          {resume && (
            <>
              <dl className="student-summary student-document-metadata">
                <div><dt>File</dt><dd>{resume.original_filename}</dd></div>
                <div><dt>Type and size</dt><dd>{resume.content_type === PDF_TYPE ? 'PDF' : 'DOCX'} · {documentSize(resume.size_bytes)}</dd></div>
                <div><dt>Last saved</dt><dd><time dateTime={resume.updated_at || resume.uploaded_at}>{new Date(resume.updated_at || resume.uploaded_at).toLocaleDateString()}</time></dd></div>
                <div><dt>Status</dt><dd>Resume on file</dd></div>
              </dl>
              {!onboarding && <div className="student-document-actions">
                <button type="button" className={secondary} disabled={Boolean(busy)} onClick={() => run('download', download)}>
                  {busy === 'download' ? 'Preparing download…' : 'Download resume'}
                </button>
                <button ref={removeButton} type="button" className={secondary} disabled={Boolean(busy)} onClick={() => setConfirmRemoval(true)}>
                  Remove resume
                </button>
              </div>}
            </>
          )}
          {resume === null && <p>No resume on file. Uploading one is optional.</p>}
          {onboarding && selected && <p>Choose Upload resume to save the selected file before you finish onboarding.</p>}
          {resume !== undefined && (
            <DocumentDropzone accept={`.pdf,.docx,${PDF_TYPE},${DOCX_TYPE}`} onSelect={choose} busy={Boolean(busy)}
              browseLabel={resume ? 'Browse for a replacement' : 'Browse files'} formatHint="Drop a PDF or DOCX here, up to 5 MiB.">
              {selected && <>
                <p className="student-selected-document"><strong>{selected.name}</strong> · {documentSize(selected.size)}</p>
                <div className="student-document-actions">
                  <button type="button" className={primary} disabled={Boolean(busy)}
                    onClick={() => run(resume ? 'replace' : 'upload', () => save(selected))}>
                    {busy === 'upload' || busy === 'replace' ? 'Uploading…' : resume ? 'Replace resume' : 'Upload resume'}
                  </button>
                  <button type="button" className={secondary} disabled={Boolean(busy)} onClick={clearSelection}>Remove selected file</button>
                </div>
              </>}
            </DocumentDropzone>
          )}
          {error && <p className="student-error" role="alert">{error}</p>}
          {onboarding && !resume && (
            <button type="button" className={secondary} disabled={Boolean(busy)} onClick={() => {
              clearSelection()
              setSkipped(true)
            }}>Skip for now</button>
          )}
        </>
      )}
      {confirmRemoval && <ConfirmationDialog
        title="Remove resume?"
        description="This will remove your saved resume from your profile. You can upload a new resume at any time."
        confirmLabel="Remove resume" pendingLabel="Removing…" destructive returnFocus={removeButton} fallbackFocus={heading}
        onCancel={() => setConfirmRemoval(false)}
        errorMessage={(caught) => requestError(caught, 'remove')}
        onConfirm={async () => {
          await remove()
          clearSelection()
          toast.success(success.remove, { id: 'resume-document-action' })
        }}>
        <p>Your other profile information will remain unchanged.</p>
      </ConfirmationDialog>}
    </section>
  )
}
