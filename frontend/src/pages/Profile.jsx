import { useEffect, useMemo, useState } from 'react'
import { toast } from 'sonner'
import ConfirmationDialog from '../components/common/ConfirmationDialog.jsx'
import {
  BookOpen,
  CheckCircle2,
  GraduationCap,
  ShieldCheck,
  UserRound,
} from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import StudentProfile from '../features/studentProfile/StudentProfile.jsx'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  ErrorState,
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import ProfileSkeleton from '../components/loading/ProfileSkeleton.jsx'
import {
  AccountSecurity,
  ProfileFormCard,
  ProfileHeader,
  ProfileTabs,
  SelectField,
  SkillGroup,
  TextField,
  VerifiedSkills,
} from '../components/profile/ProfileComponents.jsx'
import {
  careerDomains,
  careerRolesByDomain,
  degrees,
  educationLevels,
  academicYears,
  graduationYears,
  experienceLevels,
  learningAvailability,
  learningFormats,
  learningLanguages,
  preparationDurations,
} from '../data/onboardingOptions.js'
import { getPreviewState } from '../mocks/previewStates.js'
import { useAuth } from '../hooks/useAuth.js'

function NeutralProfile({ user }) {
  return (
    <>
      <PageHeader
        eyebrow="Student workspace"
        title="My Profile"
        description="Review your account information, career context and learning preferences."
      />
      <ProfileHeader user={user} />
      <div className="profile-neutral-banner">
        <ShieldCheck aria-hidden="true" />
        <div>
          <h2>Profile details are not connected yet.</h2>
          <p>
            Your authenticated name and email are shown from the approved
            account response. Education, career goals, skills and preferences
            will appear after profile services are available.
          </p>
        </div>
      </div>
      <SectionCard title="Profile areas" eyebrow="Coming with profile services">
        <div className="profile-area-grid">
          {[
            'Personal Information',
            'Education',
            'Career Goals',
            'Skills',
            'Learning Preferences',
            'Account Security',
          ].map((item) => (
            <article key={item}>
              <UserRound aria-hidden="true" />
              <h3>{item}</h3>
              <p>
                Unavailable until an authoritative profile contract is
                connected.
              </p>
            </article>
          ))}
        </div>
      </SectionCard>
    </>
  )
}

function PreviewProfile({ user, data, onLogout }) {
  const [active, setActive] = useState('Personal Information')
  const [editing, setEditing] = useState(false)
  const [nextTab, setNextTab] = useState(null)
  const [skillGroup, setSkillGroup] = useState(null)
  const [skillName, setSkillName] = useState('')
  const [draft, setDraft] = useState({
    ...data,
    personal: { phone: '', location: '', bio: '' },
    skills: {
      ...data.skills,
      technical: [...data.skills.technical],
      soft: [...data.skills.soft],
    },
  })
  const [original, setOriginal] = useState(draft)
  const dirty = JSON.stringify(draft) !== JSON.stringify(original)
  const roleOptions = useMemo(
    () => careerRolesByDomain[draft.career.careerDomain] || [],
    [draft.career.careerDomain],
  )
  function switchTab(tab) {
    if (tab === active) return
    if (dirty || skillName.trim()) {
      setNextTab(tab)
      return
    }
    leaveTab(tab)
  }
  function leaveTab(tab) {
    cancelChanges()
    setActive(tab)
  }
  function applyPreview() {
    setOriginal(draft)
    setEditing(false)
    setSkillGroup(null)
    setSkillName('')
    toast.info('Preview changes applied for this visit.', { id: 'profile-preview' })
  }
  function cancelChanges() {
    setDraft(original)
    setEditing(false)
    setSkillGroup(null)
    setSkillName('')
  }
  function update(section, key, value) {
    setDraft((current) => ({
      ...current,
      [section]: { ...current[section], [key]: value },
    }))
  }
  function addSkill() {
    const normalized = skillName.trim().replace(/\s+/g, ' ')
    if (!normalized) return
    setDraft((current) =>
      current.skills[skillGroup].includes(normalized)
        ? current
        : {
            ...current,
            skills: {
              ...current.skills,
              [skillGroup]: [...current.skills[skillGroup], normalized],
            },
          },
    )
    setSkillGroup(null)
    setSkillName('')
    setEditing(true)
  }
  function removeSkill(group, skill) {
    setDraft((current) => ({
      ...current,
      skills: {
        ...current.skills,
        [group]: current.skills[group].filter((item) => item !== skill),
      },
    }))
    setEditing(true)
  }
  const section =
    active === 'Personal Information' ? (
      <ProfileFormCard
        title="Personal information"
        eyebrow="Account details"
        editing={editing}
        onEdit={() => setEditing(true)}
        onSave={applyPreview}
        onCancel={cancelChanges}
        dirty={dirty}
      >
        <div className="profile-form-grid">
          <TextField label="Full name" value={user?.full_name} disabled />
          <TextField label="Email address" value={user?.email} disabled />
          <TextField
            label="Phone number (optional)"
            value={draft.personal.phone}
            onChange={(value) => update('personal', 'phone', value)}
            disabled={!editing}
          />
          <TextField
            label="Location (optional)"
            value={draft.personal.location}
            onChange={(value) => update('personal', 'location', value)}
            disabled={!editing}
          />
        </div>
        <label className="profile-field">
          <span>Professional bio (optional)</span>
          <textarea
            value={draft.personal.bio}
            onChange={(event) => update('personal', 'bio', event.target.value)}
            disabled={!editing}
            maxLength={500}
          />
        </label>
        <p className="profile-disclaimer">
          Name and email come from AuthContext. Email changes require a secure
          backend workflow.
        </p>
      </ProfileFormCard>
    ) : active === 'Education' ? (
      <ProfileFormCard
        title="Educational background"
        eyebrow="From onboarding options"
        editing={editing}
        onEdit={() => setEditing(true)}
        onSave={applyPreview}
        onCancel={cancelChanges}
        dirty={dirty}
      >
        <div className="profile-form-grid">
          <SelectField
            label="Education level"
            value={draft.education.educationLevel}
            options={educationLevels}
            onChange={(value) => update('education', 'educationLevel', value)}
            disabled={!editing}
          />
          <TextField
            label="Institution or university"
            value={draft.education.institution}
            onChange={(value) => update('education', 'institution', value)}
            disabled={!editing}
          />
          <SelectField
            label="Degree or course"
            value={draft.education.degree}
            options={degrees}
            onChange={(value) => update('education', 'degree', value)}
            disabled={!editing}
          />
          <TextField
            label="Branch or specialization"
            value={draft.education.specialization}
            onChange={(value) => update('education', 'specialization', value)}
            disabled={!editing}
          />
          <SelectField
            label="Current academic year"
            value={draft.education.academicYear}
            options={academicYears}
            onChange={(value) => update('education', 'academicYear', value)}
            disabled={!editing}
          />
          <SelectField
            label="Expected graduation year"
            value={draft.education.graduationYear}
            options={graduationYears}
            onChange={(value) => update('education', 'graduationYear', value)}
            disabled={!editing}
          />
        </div>
        <p className="profile-disclaimer">
          Preview edits do not mark onboarding complete or create educational
          records.
        </p>
      </ProfileFormCard>
    ) : active === 'Career Goals' ? (
      <ProfileFormCard
        title="Career goals"
        eyebrow="Temporary preview context"
        editing={editing}
        onEdit={() => setEditing(true)}
        onSave={applyPreview}
        onCancel={cancelChanges}
        dirty={dirty}
      >
        <div className="profile-form-grid">
          <SelectField
            label="Career domain"
            value={draft.career.careerDomain}
            options={careerDomains}
            onChange={(value) => update('career', 'careerDomain', value)}
            disabled={!editing}
          />
          <SelectField
            label="Target role"
            value={draft.career.targetRole}
            options={[...roleOptions, 'Not Decided Yet']}
            onChange={(value) => update('career', 'targetRole', value)}
            disabled={!editing}
          />
          <SelectField
            label="Experience level"
            value={draft.career.experienceLevel}
            options={experienceLevels}
            onChange={(value) => update('career', 'experienceLevel', value)}
            disabled={!editing}
          />
        </div>
        <label className="profile-field">
          <span>Career objective (optional)</span>
          <textarea
            value={draft.career.careerObjective}
            onChange={(event) =>
              update('career', 'careerObjective', event.target.value)
            }
            disabled={!editing}
            maxLength={500}
          />
        </label>
        <p className="profile-disclaimer">
          Changing a target role may affect future recommendations, roadmap and
          assessment context after backend confirmation. It does not reset
          progress in this preview.
        </p>
      </ProfileFormCard>
    ) : active === 'Skills' ? (
      <div className="profile-stack">
        <ProfileFormCard
          title="Self-reported skills"
          eyebrow="Editable preview"
          editing={editing}
          onEdit={() => setEditing(true)}
          onSave={applyPreview}
          onCancel={cancelChanges}
          dirty={dirty}
        >
          <SkillGroup
            title="Technical skills"
            skills={draft.skills.technical}
            editable={editing}
            onAdd={() => { setSkillGroup('technical'); setSkillName('') }}
            onRemove={(skill) => removeSkill('technical', skill)}
          />
          <SkillGroup
            title="Soft skills"
            skills={draft.skills.soft}
            editable={editing}
            onAdd={() => { setSkillGroup('soft'); setSkillName('') }}
            onRemove={(skill) => removeSkill('soft', skill)}
          />
          {editing && skillGroup && <div className="student-fields">
            <label className="student-field">
              <span>{skillGroup === 'technical' ? 'Technical skill' : 'Soft skill'}</span>
              <input value={skillName} maxLength={80} onChange={(event) => setSkillName(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') { event.preventDefault(); addSkill() }
                  if (event.key === 'Escape') { setSkillGroup(null); setSkillName('') }
                }} />
            </label>
            <div className="student-document-actions">
              <button type="button" className="button button--primary button--small"
                onClick={addSkill} disabled={!skillName.trim()}>Add skill</button>
              <button type="button" className="button button--secondary button--small"
                onClick={() => { setSkillGroup(null); setSkillName('') }}>Cancel</button>
            </div>
          </div>}
          <p className="profile-disclaimer">
            Self-reported skills are not verified proficiency.
          </p>
        </ProfileFormCard>
        <VerifiedSkills skills={draft.skills.verified} />
        <SectionCard
          title="Resume-derived skills"
          eyebrow="Document-derived information"
        >
          <SkillGroup
            title="Mentioned in resume preview"
            skills={draft.skills.resumeDerived}
            tone="accent"
          />
          <p className="profile-disclaimer">
            Resume keywords are not automatically merged into verified skills.
          </p>
          <Link to="/resume" className="button button--secondary button--small">
            View Resume Analyzer
          </Link>
        </SectionCard>
      </div>
    ) : active === 'Learning Preferences' ? (
      <ProfileFormCard
        title="Learning preferences"
        eyebrow="From onboarding options"
        editing={editing}
        onEdit={() => setEditing(true)}
        onSave={applyPreview}
        onCancel={cancelChanges}
        dirty={dirty}
      >
        <div className="profile-form-grid">
          <SelectField
            label="Daily availability"
            value={draft.preferences.availability}
            options={learningAvailability}
            onChange={(value) => update('preferences', 'availability', value)}
            disabled={!editing}
          />
          <SelectField
            label="Preferred format"
            value={draft.preferences.learningFormat}
            options={learningFormats}
            onChange={(value) => update('preferences', 'learningFormat', value)}
            disabled={!editing}
          />
          <SelectField
            label="Preferred language"
            value={draft.preferences.learningLanguage}
            options={learningLanguages}
            onChange={(value) =>
              update('preferences', 'learningLanguage', value)
            }
            disabled={!editing}
          />
          <SelectField
            label="Preparation duration"
            value={draft.preferences.preparationDuration}
            options={preparationDurations}
            onChange={(value) =>
              update('preferences', 'preparationDuration', value)
            }
            disabled={!editing}
          />
        </div>
        <p className="profile-disclaimer">
          Future recommendations may use these preferences after backend
          persistence. No recommendations were regenerated.
        </p>
      </ProfileFormCard>
    ) : (
      <AccountSecurity user={user} onLogout={onLogout} />
    )
  return (
    <>
      <PageHeader
        eyebrow="Development preview"
        title="My Profile"
        description="Review your account information, career context and learning preferences."
      />
      <ProfileHeader user={user} role={draft.career.targetRole} />
      <div className="profile-preview-banner">
        <CheckCircle2 aria-hidden="true" /> Preview edits are temporary and are
        not saved to your account.
      </div>
      <ProfileTabs active={active} onChange={switchTab} />
      <div className="profile-tab-content">{section}</div>
      {nextTab && <ConfirmationDialog title="Discard preview changes?"
        description="Your last applied preview values will be kept."
        confirmLabel="Discard changes" cancelLabel="Keep editing" destructive
        onCancel={() => setNextTab(null)} onConfirm={() => leaveTab(nextTab)} />}
    </>
  )
}

export default function Profile() {
  const [params] = useSearchParams()
  return import.meta.env.DEV && params.has('state') ? <ProfilePreviewPage /> : <StudentProfile />
}

function ProfilePreviewPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const state = getPreviewState()
  const [data, setData] = useState(null)
  useEffect(() => {
    if (!import.meta.env.DEV || state !== 'existing') return undefined
    let active = true
    const demoModulePath = '/src/mocks/' + 'profile.js'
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
  async function handleLogout() {
    try {
      await logout()
      navigate('/login', { replace: true })
    } catch {
      navigate('/login', { replace: true })
    }
  }

  let content
  if (state === 'loading' || (state === 'existing' && !data))
    content = <ProfileSkeleton />
  else if (state === 'error' || data?.error)
    content = <ErrorState onRetry={() => window.location.reload()} />
  else if (state === 'empty')
    content = (
      <SectionCard title="My Profile" eyebrow="Empty state">
        <div className="profile-empty-inline">
          <UserRound aria-hidden="true" />
          <p>
            Additional profile data is unavailable until profile services are
            connected.
          </p>
        </div>
      </SectionCard>
    )
  else if (state === 'existing')
    content = (
      <PreviewProfile
        user={user}
        data={data.profilePreview}
        onLogout={handleLogout}
      />
    )
  else content = <NeutralProfile user={user} />
  return (
    <StudentLayout title="My Profile" student={identity} pageState={state}>
      <div className="profile-page">{content}</div>
    </StudentLayout>
  )
}
