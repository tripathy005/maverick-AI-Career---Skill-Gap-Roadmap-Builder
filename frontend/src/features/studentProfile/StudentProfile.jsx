import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import ConfirmationDialog from '../../components/common/ConfirmationDialog.jsx'
import StudentLayout from '../../components/portal/StudentLayout.jsx'
import { useAuth } from '../../hooks/useAuth.js'
import { useProfileOptions, useSaveStudentProfile, useStudentProfile } from '../../hooks/useStudentProfile.js'
import CertificateDocuments from './CertificateDocuments.jsx'
import { ProfileFields, ProfileValues } from './ProfileFields.jsx'
import ResumeDocuments from './ResumeDocuments.jsx'
import { certificationSection, errorText, profileSections, sectionValues, validationErrors } from './fields.js'

function certificationMessage(next, previous) {
  if (next.length < previous.length) return 'Certification removed.'
  if (next.length > previous.length) return 'Certification added.'
  return 'Certifications updated.'
}

export default function StudentProfile() {
  const { user } = useAuth()
  const profileQuery = useStudentProfile()
  const options = useProfileOptions()
  const save = useSaveStudentProfile()
  const profile = profileQuery.data.profile
  const [editing, setEditing] = useState(null)
  const [draft, setDraft] = useState({})
  const [original, setOriginal] = useState({})
  const [errors, setErrors] = useState({})
  const [notice, setNotice] = useState('')
  const [discard, setDiscard] = useState(false)
  const [removalDraft, setRemovalDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const saving = useRef(false)
  const editor = useRef(null)
  const profileHeading = useRef(null)
  const cancelButton = useRef(null)
  const saveButton = useRef(null)
  const dirty = editing !== null && JSON.stringify(draft) !== JSON.stringify(original)

  useEffect(() => {
    if (!dirty) return
    const warn = (event) => { event.preventDefault(); event.returnValue = true }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  useEffect(() => {
    if (editing !== null) editor.current?.focus()
  }, [editing])

  function begin(section) {
    const values = sectionValues(section, profile)
    setOriginal(values)
    setDraft(section === certificationSection && values.certifications.length === 0
      ? { certifications: [''] } : values)
    setErrors({})
    setNotice('')
    setEditing(section.title)
  }

  function cancel() {
    if (dirty) {
      setDiscard(true)
      return
    }
    closeEditor()
  }

  function closeEditor() {
    setEditing(null)
    setErrors({})
    setNotice('')
  }

  function update(name, value) {
    setDraft((current) => ({
      ...current, [name]: value,
      ...(name === 'career_domain' && value !== current.career_domain ? { target_job_role: '' } : {}),
      ...(name === 'has_previous_projects' && !value ? { projects: [] } : {}),
    }))
    setErrors((current) => ({ ...current, [name]: undefined }))
  }

  function submit(event, section) {
    event.preventDefault()
    if (saving.current || !dirty) return
    const issues = validationErrors(section, draft, options.data)
    setErrors(issues)
    if (Object.keys(issues).length) return
    const payload = Object.fromEntries(Object.entries(draft).filter(([name, value]) =>
      JSON.stringify(value) !== JSON.stringify(original[name])))
    if (section === certificationSection && payload.certifications.length < original.certifications.length) {
      setRemovalDraft(payload)
      return
    }
    void saveSection(payload, section)
  }

  async function saveSection(payload, section, confirmRemoval = false) {
    if (saving.current) return
    saving.current = true
    setBusy(true)
    setNotice('')
    try {
      await save(payload, true)
      setEditing(null)
      toast.success(section === certificationSection
        ? certificationMessage(payload.certifications, original.certifications)
        : `${section.title} saved.`, { id: 'student-profile-save' })
    } catch (error) {
      setErrors(error.fieldErrors ?? {})
      setNotice('We couldn’t confirm your change. Your edits are still here.')
      if (confirmRemoval) throw error
      if (!Object.keys(error.fieldErrors ?? {}).length) {
        toast.error('Could not save your profile. Try again.', { id: 'student-profile-save' })
      }
    } finally {
      saving.current = false
      setBusy(false)
    }
  }

  const name = profile.full_name || user.full_name
  const identity = { name, initials: name?.split(/\\s+/).map((part) => part[0]).join('').slice(0, 2).toUpperCase() }
  return <StudentLayout title="My Profile" student={identity}>
    <div className="student-profile">
      <header className="student-panel">
        <h1 ref={profileHeading} tabIndex={-1}>{name || 'My Profile'}</h1>
        <p>{profile.email}</p>
        <p>Onboarding {profileQuery.data.completed ? 'complete' : 'incomplete'}</p>
      </header>
      {notice && <p role={editing ? 'alert' : 'status'}>{notice}</p>}
      {profileSections.map((section) => <section className="student-panel" key={section.title}>
          <div className="student-panel-heading">
            <h2 tabIndex={editing === section.title ? -1 : undefined} ref={editing === section.title ? editor : undefined}>{section.title}</h2>
            {editing === null && <button type="button" className="button button--secondary button--small"
              onClick={() => begin(section)} aria-label={section === certificationSection && !profile.certifications?.length
                ? 'Add certification' : `Edit ${section.title.toLowerCase()}`}>
              {section === certificationSection && !profile.certifications?.length ? 'Add certification' : 'Edit'}
            </button>}
          </div>
          {editing === section.title ? <form className="student-form" onSubmit={(event) => submit(event, section)} noValidate>
            <fieldset disabled={busy}>
              <ProfileFields section={section} values={draft} options={options.data} update={update} errors={errors} />
              {errorText(errors.non_field_errors || errors.detail) && <p className="student-error" role="alert">
                {errorText(errors.non_field_errors || errors.detail)}</p>}
              <div className="student-actions">
                <button ref={cancelButton} type="button" className="button button--secondary" onClick={cancel}>Cancel</button>
                <button ref={saveButton} type="submit" className="button button--primary" disabled={!dirty}>{busy ? 'Saving…' : 'Save changes'}</button>
              </div>
            </fieldset>
          </form> : section === certificationSection && !profile.certifications?.length
            ? <p>No certification names saved.</p>
            : <ProfileValues section={section} values={profile} options={options.data} />}
        </section>)}
      <CertificateDocuments />
      <ResumeDocuments />
      {discard && <ConfirmationDialog
        title="Discard unsaved changes?"
        description="Your profile will keep the information from your last save."
        confirmLabel="Discard changes" cancelLabel="Keep editing" destructive returnFocus={cancelButton} fallbackFocus={profileHeading}
        onCancel={() => setDiscard(false)} onConfirm={closeEditor} />}
      {removalDraft && <ConfirmationDialog
        title="Remove certification names?"
        description="Saving these changes removes the selected names from your profile. Uploaded certificate files stay in Certificate files."
        confirmLabel="Save changes" pendingLabel="Saving…" destructive returnFocus={saveButton} fallbackFocus={profileHeading}
        onCancel={() => setRemovalDraft(null)}
        onConfirm={() => saveSection(removalDraft, certificationSection, true)} />}
    </div>
  </StudentLayout>
}
