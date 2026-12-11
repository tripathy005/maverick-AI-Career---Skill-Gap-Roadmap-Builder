import {
  BookOpen,
  Check,
  LockKeyhole,
  ShieldCheck,
  UserRound,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import PasswordInput from '../auth/PasswordInput.jsx'
import PasswordRequirements from '../auth/PasswordRequirements.jsx'

export function ProfileHeader({ user, role }) {
  const name = user?.full_name || 'Student'
  const initials = name
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()
  return (
    <section className="profile-header-card">
      <div className="profile-avatar">
        {initials || <UserRound aria-hidden="true" />}
      </div>
      <div className="profile-header-info">
        <p className="eyebrow">Authenticated account</p>
        <h2>{name}</h2>
        <p>{user?.email || 'Account email unavailable'}</p>
        <span>{role || 'Career goal not available yet'}</span>
      </div>
      <div className="profile-completeness">
        <strong>Preview profile</strong>
        <small>Completeness is unavailable without profile data.</small>
      </div>
    </section>
  )
}

export function ProfileTabs({ active, onChange }) {
  const tabs = [
    'Personal Information',
    'Education',
    'Career Goals',
    'Skills',
    'Learning Preferences',
    'Account Security',
  ]
  return (
    <nav className="profile-tabs" aria-label="Profile sections">
      {tabs.map((tab) => (
        <button
          type="button"
          key={tab}
          className={active === tab ? 'is-active' : ''}
          aria-current={active === tab ? 'page' : undefined}
          onClick={() => onChange(tab)}
        >
          {tab}
        </button>
      ))}
    </nav>
  )
}

export function ProfileFormCard({
  title,
  eyebrow,
  children,
  editing,
  onEdit,
  onSave,
  onCancel,
  dirty,
  disabled = false,
}) {
  return (
    <section className="profile-form-card">
      <div className="profile-form-heading">
        <div>
          <p className="card-eyebrow">{eyebrow}</p>
          <h3>{title}</h3>
        </div>
        {!editing && (
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={onEdit}
            disabled={disabled}
          >
            Edit
          </button>
        )}
      </div>
      {children}
      {editing && (
        <div className="profile-form-actions">
          <span>{dirty ? 'Unsaved preview changes' : 'No changes yet'}</span>
          <div>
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
              onClick={onSave}
            >
              Apply Preview Changes
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

export function TextField({
  label,
  value,
  onChange,
  disabled = false,
  type = 'text',
}) {
  return (
    <label className="profile-field">
      <span>{label}</span>
      <input
        type={type}
        value={value || ''}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
      />
    </label>
  )
}
export function SelectField({
  label,
  value,
  options,
  onChange,
  disabled = false,
}) {
  return (
    <label className="profile-field">
      <span>{label}</span>
      <select
        value={value || ''}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
      >
        <option value="">Select an option</option>
        {options.map((option) => (
          <option key={option}>{option}</option>
        ))}
      </select>
    </label>
  )
}

export function SkillGroup({
  title,
  skills,
  tone = 'blue',
  editable = false,
  onRemove,
  onAdd,
}) {
  return (
    <div className="profile-skill-group">
      <div className="profile-skill-heading">
        <h4>{title}</h4>
        {editable && (
          <button type="button" className="text-action" onClick={onAdd}>
            Add skill
          </button>
        )}
      </div>
      {skills.length ? (
        <div className={`profile-skill-chips profile-skill-chips--${tone}`}>
          {skills.map((skill) => (
            <span key={skill}>
              {skill}
              {editable && (
                <button
                  type="button"
                  aria-label={`Remove ${skill}`}
                  onClick={() => onRemove(skill)}
                >
                  <X aria-hidden="true" />
                </button>
              )}
            </span>
          ))}
        </div>
      ) : (
        <p className="profile-muted">No skills available.</p>
      )}
    </div>
  )
}

export function VerifiedSkills({ skills }) {
  return (
    <section className="profile-form-card">
      <div className="profile-form-heading">
        <div>
          <p className="card-eyebrow">Assessment-derived information</p>
          <h3>Verified skills</h3>
        </div>
        <ShieldCheck aria-hidden="true" />
      </div>
      {skills.length ? (
        <SkillGroup
          title="Assessment-verified"
          skills={skills}
          tone="verified"
        />
      ) : (
        <div className="profile-empty-inline">
          <LockKeyhole aria-hidden="true" />
          <p>No assessment-verified skills are available yet.</p>
          <Link to="/assessments">View Assessments</Link>
        </div>
      )}
      <p className="profile-disclaimer">
        Verified proficiency is backend-controlled and cannot be edited
        manually.
      </p>
    </section>
  )
}

export function AccountSecurity({ user, onLogout }) {
  const [passwords, setPasswords] = useState({
    current: '',
    next: '',
    confirm: '',
  })
  const [error, setError] = useState('')
  function update(key, value) {
    setPasswords((current) => ({ ...current, [key]: value }))
    setError('')
  }
  function submit(event) {
    event.preventDefault()
    if (!passwords.current || !passwords.next || !passwords.confirm)
      return setError('Complete all password fields.')
    if (passwords.next !== passwords.confirm)
      return setError('New passwords do not match.')
    setError(
      'Password changes are unavailable until a backend contract is approved.',
    )
  }
  return (
    <div className="profile-security-grid">
      <section className="profile-form-card">
        <div className="profile-form-heading">
          <div>
            <p className="card-eyebrow">Account access</p>
            <h3>Account security</h3>
          </div>
          <ShieldCheck aria-hidden="true" />
        </div>
        <TextField label="Account email" value={user?.email} disabled />
        <p className="profile-disclaimer">
          Email changes, verification and session management require approved
          backend workflows.
        </p>
        <button
          type="button"
          className="button button--secondary button--small"
          onClick={onLogout}
        >
          Sign Out
        </button>
      </section>
      <section className="profile-form-card">
        <div className="profile-form-heading">
          <div>
            <p className="card-eyebrow">Future backend action</p>
            <h3>Change password</h3>
          </div>
          <LockKeyhole aria-hidden="true" />
        </div>
        <form onSubmit={submit} className="profile-password-form">
          <PasswordInput
            id="profile-current-password"
            label="Current password"
            value={passwords.current}
            onChange={(event) => update('current', event.target.value)}
            error={error}
          />
          <PasswordInput
            id="profile-new-password"
            label="New password"
            value={passwords.next}
            onChange={(event) => update('next', event.target.value)}
            error=""
          />
          <PasswordRequirements value={passwords.next} />
          <PasswordInput
            id="profile-confirm-password"
            label="Confirm new password"
            value={passwords.confirm}
            onChange={(event) => update('confirm', event.target.value)}
            error=""
          />
          <button
            type="submit"
            className="button button--primary button--small"
            disabled
          >
            Change Password
          </button>
        </form>
        <p className="profile-disclaimer">
          Submission is disabled because no password-change API is available.
        </p>
      </section>
    </div>
  )
}
