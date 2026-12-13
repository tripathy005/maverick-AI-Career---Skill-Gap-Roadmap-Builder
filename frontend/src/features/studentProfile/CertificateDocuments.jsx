import { useId, useRef, useState } from 'react'
import { FileText } from 'lucide-react'
import { toast } from 'sonner'
import ConfirmationDialog from '../../components/common/ConfirmationDialog.jsx'
import { useStudentCertificates } from '../../hooks/useStudentCertificates.js'
import { documentSize } from '../../utils/studentDocuments.js'
import DocumentDropzone from './DocumentDropzone.jsx'
import DocumentFileCard from './DocumentFileCard.jsx'
import { errorText } from './fields.js'
import { CERTIFICATE_ACCEPT, MAX_CERTIFICATES, MAX_CERTIFICATE_BATCH, certificateFormats, validateCertificateFile } from './certificateDocuments.js'

const secondary = 'button button--secondary button--small'
const primary = 'button button--primary button--small'
const uploadToast = 'certificate-file-upload'

function requestError(error, action) {
  if (error.status === 401) return 'Your session has expired. Sign in and try again.'
  if (error.status === 403) return 'The request was denied. Check your session and try again.'
  if (error.status === 404) return 'This certificate file is no longer available.'
  if (error.status === 413) return 'This upload is too large for the server. Try fewer or smaller files.'
  if (error.status === 429) return 'Too many requests. Wait a moment and try again.'
  if (action === 'download') return 'Could not prepare the certificate download. Try again for a fresh link.'
  return `Could not confirm the certificate ${action}. Try again.`
}

function CertificateRow({ item, onboarding, actions, heading }) {
  const [downloading, setDownloading] = useState(false)
  const [confirmRemoval, setConfirmRemoval] = useState(false)
  const [downloadError, setDownloadError] = useState('')
  const downloadPending = useRef(false)
  const removeButton = useRef(null)

  async function download() {
    if (downloadPending.current) return
    downloadPending.current = true
    setDownloading(true)
    setDownloadError('')
    try {
      await actions.download(item.id)
    } catch (error) {
      const message = requestError(error, 'download')
      setDownloadError(message)
      toast.error(message, { id: `certificate-download-${item.id}` })
      if (error.status === 404) void actions.query.refetch()
    } finally {
      downloadPending.current = false
      setDownloading(false)
    }
  }

  return (
    <li>
      <DocumentFileCard file={item} format={certificateFormats[item.content_type] ?? item.content_type}
        date={item.uploaded_at} dateLabel="Uploaded">
        {!onboarding && <div className="student-document-actions">
          <button type="button" className={secondary} disabled={downloading}
            aria-label={`Download ${item.original_filename}`} onClick={download}>
            {downloading ? 'Preparing download…' : 'Download'}
          </button>
          <button type="button" className={secondary} ref={removeButton} disabled={downloading}
            aria-label={`Remove ${item.original_filename}`} onClick={() => setConfirmRemoval(true)}>Remove</button>
        </div>}
      </DocumentFileCard>
      {downloadError && <p className="student-error" role="alert">{downloadError}</p>}
      {confirmRemoval && <ConfirmationDialog title="Remove certificate document?"
        description="The uploaded file will be removed from My Profile. Your certification names will stay saved."
        confirmLabel="Remove document" pendingLabel="Removing…" destructive
        returnFocus={removeButton} fallbackFocus={heading} onCancel={() => setConfirmRemoval(false)}
        errorMessage={(error) => requestError(error, 'removal')}
        onConfirm={async () => {
          await actions.remove(item.id)
          toast.success('Certificate document removed.', { id: `certificate-remove-${item.id}` })
        }} />}
    </li>
  )
}

export default function CertificateDocuments({ onboarding = false, onBusy }) {
  const actions = useStudentCertificates()
  const { query } = actions
  const id = useId()
  const heading = useRef(null)
  const pending = useRef(false)
  const nextId = useRef(0)
  const [selected, setSelected] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fileErrors, setFileErrors] = useState({})
  const [skipped, setSkipped] = useState(false)
  const available = query.data ? Math.min(MAX_CERTIFICATE_BATCH, Math.max(0, MAX_CERTIFICATES - query.data.length)) : 0

  function choose(files) {
    if (pending.current) return
    if (files.length > available) {
      setError(`Select up to ${available} certificate ${available === 1 ? 'file' : 'files'} for this upload.`)
      return
    }
    const choices = files.map((file) => ({ id: ++nextId.current, file, issue: validateCertificateFile(file) }))
    setSelected(choices)
    setError('')
    setFileErrors({})
  }

  async function submit() {
    if (pending.current || !selected.length || selected.length > available || selected.some(({ issue }) => issue)) return
    pending.current = true
    setBusy(true)
    onBusy?.(true)
    setError('')
    setFileErrors({})
    toast.loading('Uploading certificate files…', { id: uploadToast })
    try {
      await actions.upload(selected.map(({ file }) => file))
      toast.success(selected.length === 1 ? 'Certificate uploaded.' : 'Certificates uploaded.', { id: uploadToast })
      setSelected([])
    } catch (caught) {
      const details = caught.status === 400 ? caught.fieldErrors?.files : null
      if (details && !Array.isArray(details) && typeof details === 'object') {
        setFileErrors(Object.fromEntries(selected.map(({ id }, index) => [id, errorText(details[index])])))
        setError('Review the highlighted files. The upload did not save any documents.')
      } else {
        setError(errorText(details) || requestError(caught, 'upload'))
      }
      toast.error('Certificate upload could not be confirmed.', { id: uploadToast })
    } finally {
      pending.current = false
      setBusy(false)
      onBusy?.(false)
    }
  }

  return (
    <section className={`student-panel student-documents${onboarding ? ' student-documents--onboarding' : ''}`} aria-labelledby={id}>
      <div className="student-document-heading">
        <FileText size={18} strokeWidth={1.75} aria-hidden="true" />
        <h2 id={id} ref={heading} tabIndex={-1}>{onboarding ? 'Certificate files (optional)' : 'Certificate files'}</h2>
      </div>
      <p>Files are stored separately from the certification names in your profile.</p>
      {query.isPending && !query.isPaused && <p role="status">Checking for saved certificate files…</p>}
      {(query.isError || query.isPaused) && <div className="student-document-actions">
        <p role="alert">Could not load certificate files.</p>
        <button type="button" className={secondary} disabled={query.isFetching} onClick={() => query.refetch()}>Retry</button>
      </div>}
      {query.data?.length > 0 && <ul className="student-certificate-list">
        {query.data.map((item) => <CertificateRow key={item.id} item={item} onboarding={onboarding} actions={actions} heading={heading} />)}
      </ul>}
      {query.data?.length === 0 && <p className="student-profile-empty">No certificate files uploaded</p>}
      {skipped ? <div className="student-document-actions">
        <p role="status">You can upload certificate files later in My Profile.</p>
        <button type="button" className={secondary} onClick={() => setSkipped(false)}>Add files now</button>
      </div> : <>
        {query.data && (available > 0 ? (
          <DocumentDropzone accept={CERTIFICATE_ACCEPT} multiple busy={busy} onSelect={choose}
            browseLabel="Browse certificate files"
            formatHint={`Drop up to ${available} PDF, PNG or JPEG ${available === 1 ? 'file' : 'files'} here, up to 5 MiB each.`}>
            {selected.length > 0 && <>
              <ul className="student-certificate-list">
                {selected.map(({ id, file, issue }) => (
                  <li key={id} className="student-certificate-file">
                    <p><strong>{file.name}</strong> · {documentSize(file.size)}</p>
                    {(issue || fileErrors[id]) && <p className="student-error" role="alert">{issue || fileErrors[id]}</p>}
                    <button type="button" className={secondary} disabled={busy} aria-label={`Remove selected ${file.name}`}
                      onClick={() => {
                        setSelected((current) => current.filter((item) => item.id !== id))
                        setError('')
                      }}>Remove selected file</button>
                  </li>
                ))}
              </ul>
              <button type="button" className={primary} onClick={submit}
                disabled={busy || selected.length > available || selected.some(({ issue }) => issue)}>
                {busy ? 'Uploading…' : 'Upload certificate files'}
              </button>
            </>}
          </DocumentDropzone>
        ) : <p>The account limit is 25 certificate files.</p>)}
        {error && <p className="student-error" role="alert">{error}</p>}
        {onboarding && <button type="button" className={secondary} disabled={busy} onClick={() => {
          setSelected([])
          setError('')
          setFileErrors({})
          setSkipped(true)
        }}>Skip for now</button>}
      </>}
    </section>
  )
}
