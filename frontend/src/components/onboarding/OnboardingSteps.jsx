import { Check, Pencil, Sparkles } from 'lucide-react'
import {
  careerDomains,
  careerRolesByDomain,
  degrees,
  educationLevels,
  academicYears,
  graduationYears,
  learningAvailability,
  learningFormats,
  learningLanguages,
  preparationDurations,
  specializations,
  technicalSkills,
  softSkills,
  experienceLevels,
  proficiencyLevels,
} from '../../data/onboardingOptions.js'
import {
  ChoiceCards,
  FormInput,
  SearchableSkillPicker,
  SelectField,
} from './OnboardingFields.jsx'

export function EducationStep({ values, errors, update }) {
  const isGraduated = values.educationLevel === 'Graduate'
  return (
    <StepIntro
      eyebrow="Step 1 · Education"
      title="Tell us about your learning background"
      description="This helps us understand where your career journey is starting. Only fields relevant to you are required."
    >
      <div className="onboarding-form-grid">
        <SelectField
          id="education-level"
          label="Current education level"
          value={values.educationLevel}
          onChange={(value) => update('educationLevel', value)}
          options={educationLevels}
          error={errors.educationLevel}
        />
        <FormInput
          id="custom-education-level"
          label="Specify education level"
          value={values.customEducationLevel}
          onChange={(value) => update('customEducationLevel', value)}
          placeholder="Enter your education level"
          error={errors.customEducationLevel}
          disabled={values.educationLevel !== 'Other'}
        />
        <FormInput
          id="institution"
          label="College or university (optional)"
          value={values.institution}
          onChange={(value) => update('institution', value)}
          placeholder="Your institution"
        />
        <SelectField
          id="degree"
          label="Degree or course"
          value={values.degree}
          onChange={(value) => update('degree', value)}
          options={degrees}
          error={errors.degree}
          placeholder="Select your degree"
        />
        <FormInput
          id="custom-degree"
          label="Specify degree or course"
          value={values.customDegree}
          onChange={(value) => update('customDegree', value)}
          placeholder="Enter your course"
          error={errors.customDegree}
          disabled={values.degree !== 'Other'}
        />
        <SelectField
          id="specialization"
          label="Branch or specialization (optional)"
          value={values.specialization}
          onChange={(value) => update('specialization', value)}
          options={specializations}
          placeholder="Select a specialization"
        />
        <FormInput
          id="custom-specialization"
          label="Specify specialization"
          value={values.customSpecialization}
          onChange={(value) => update('customSpecialization', value)}
          placeholder="Enter your specialization"
          error={errors.customSpecialization}
          disabled={values.specialization !== 'Other'}
        />
        {!isGraduated && (
          <SelectField
            id="academic-year"
            label="Current academic year"
            value={values.academicYear}
            onChange={(value) => update('academicYear', value)}
            options={academicYears}
            error={errors.academicYear}
          />
        )}
        {values.educationLevel &&
          values.educationLevel !== 'Higher Secondary' && (
            <SelectField
              id="graduation-year"
              label="Expected graduation year"
              value={values.graduationYear}
              onChange={(value) => update('graduationYear', value)}
              options={graduationYears}
              error={errors.graduationYear}
            />
          )}
      </div>
    </StepIntro>
  )
}

export function CareerGoalStep({ values, errors, update }) {
  const roles = [
    ...(careerRolesByDomain[values.careerDomain] || []),
    'Not Decided Yet',
  ]
  return (
    <StepIntro
      eyebrow="Step 2 · Career goal"
      title="What would you like to work toward?"
      description="Choose a direction to help future assessments and learning recommendations stay relevant. You can change this later."
    >
      <div className="onboarding-stack">
        <ChoiceCards
          label="Career domain"
          options={careerDomains}
          value={values.careerDomain}
          onChange={(value) => update('careerDomain', value)}
          error={errors.careerDomain}
          columns={3}
        />
        <ChoiceCards
          label="Target job role"
          options={roles}
          value={values.targetRole}
          onChange={(value) => update('targetRole', value)}
          error={errors.targetRole}
          columns={3}
        />
        <FormInput
          id="custom-role"
          label="Specify another target role"
          value={values.customRole}
          onChange={(value) => update('customRole', value)}
          placeholder="Enter a role"
          error={errors.customRole}
          disabled={values.targetRole !== 'Other'}
        />
        <ChoiceCards
          label="Current experience level"
          options={experienceLevels}
          value={values.experienceLevel}
          onChange={(value) => update('experienceLevel', value)}
          error={errors.experienceLevel}
          columns={2}
        />
        <div className="onboarding-field">
          <label htmlFor="career-objective">Career objective (optional)</label>
          <textarea
            id="career-objective"
            value={values.careerObjective}
            onChange={(event) => update('careerObjective', event.target.value)}
            placeholder="What would you like to achieve?"
            rows="4"
          />
        </div>
        {values.targetRole === 'Not Decided Yet' && (
          <p className="onboarding-callout">
            <Sparkles aria-hidden="true" /> It is okay not to decide yet. We
            will not create a role-specific assessment or roadmap until you
            choose a target.
          </p>
        )}
      </div>
    </StepIntro>
  )
}

function MultiChoice({ label, options, selected, onToggle }) {
  return (
    <fieldset className="choice-group">
      <legend>{label}</legend>
      <div className="choice-grid choice-grid--three">
        {options.map((option) => (
          <button
            type="button"
            key={option}
            className={`choice-card ${selected.includes(option) ? 'is-selected' : ''}`}
            aria-pressed={selected.includes(option)}
            onClick={() => onToggle(option)}
          >
            <span className="choice-indicator" aria-hidden="true">
              {selected.includes(option) ? <Check /> : ''}
            </span>
            {option}
          </button>
        ))}
      </div>
    </fieldset>
  )
}

export function SkillsStep({ values, errors, update, toggleSkill }) {
  return (
    <StepIntro
      eyebrow="Step 3 · Existing skills"
      title="What do you already know?"
      description="Share a starting point so future learning can meet you where you are. These are self-reported and will not be treated as verified results."
    >
      <div className="onboarding-stack">
        <SearchableSkillPicker
          selected={values.technicalSkills}
          options={technicalSkills}
          onToggle={(skill) => toggleSkill('technicalSkills', skill)}
          onCustomAdd={(skill) => {
            if (!values.technicalSkills.includes(skill))
              update('technicalSkills', [...values.technicalSkills, skill])
            update('noPriorSkills', false)
          }}
          error={errors.skills}
        />
        <MultiChoice
          label="Soft skills (optional)"
          options={softSkills}
          selected={values.softSkills}
          onToggle={(skill) => toggleSkill('softSkills', skill)}
        />
        <ChoiceCards
          label="Self-reported proficiency"
          options={proficiencyLevels}
          value={values.proficiency}
          onChange={(value) => update('proficiency', value)}
          error={errors.proficiency}
          columns={3}
        />
        <label className="check-row">
          <input
            type="checkbox"
            checked={values.noPriorSkills}
            onChange={(event) => update('noPriorSkills', event.target.checked)}
          />
          <span>I have no prior skills or experience to add yet.</span>
        </label>
      </div>
    </StepIntro>
  )
}

export function PreferencesStep({ values, update }) {
  return (
    <StepIntro
      eyebrow="Step 4 · Learning preferences"
      title="How would you like to learn?"
      description="These preferences are optional and help guide future recommendations. They do not guarantee a readiness date or specific resource format."
    >
      <div className="onboarding-form-grid">
        <SelectField
          id="availability"
          label="Daily learning availability (optional)"
          value={values.availability}
          onChange={(value) => update('availability', value)}
          options={learningAvailability}
        />
        <SelectField
          id="learning-format"
          label="Preferred learning format (optional)"
          value={values.learningFormat}
          onChange={(value) => update('learningFormat', value)}
          options={learningFormats}
        />
        <SelectField
          id="learning-language"
          label="Preferred learning language (optional)"
          value={values.learningLanguage}
          onChange={(value) => update('learningLanguage', value)}
          options={learningLanguages}
        />
        <SelectField
          id="preparation-duration"
          label="Career preparation duration (optional)"
          value={values.preparationDuration}
          onChange={(value) => update('preparationDuration', value)}
          options={preparationDurations}
        />
      </div>
    </StepIntro>
  )
}

function StepIntro({ eyebrow, title, description, children }) {
  return (
    <div className="onboarding-step">
      <div className="onboarding-step-heading">
        <p className="eyebrow">{eyebrow}</p>
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      {children}
    </div>
  )
}

export function ReviewStep({ values, goTo, onSubmit, submitting }) {
  const role =
    values.targetRole === 'Other'
      ? values.customRole
      : values.targetRole || 'Not decided yet'
  const degree =
    values.degree === 'Other'
      ? values.customDegree
      : values.degree || 'Not provided'
  const specialization =
    values.specialization === 'Other'
      ? values.customSpecialization
      : values.specialization || 'Not provided'
  const educationLevel =
    values.educationLevel === 'Other'
      ? values.customEducationLevel
      : values.educationLevel
  const sections = [
    {
      title: 'Education',
      step: 0,
      rows: [
        ['Level', educationLevel || 'Not provided'],
        ['Degree', degree],
        ['Specialization', specialization],
        ['Institution', values.institution || 'Not provided'],
      ],
    },
    {
      title: 'Career goal',
      step: 1,
      rows: [
        ['Domain', values.careerDomain || 'Not provided'],
        ['Target role', role],
        ['Experience', values.experienceLevel || 'Not provided'],
      ],
    },
    {
      title: 'Existing skills',
      step: 2,
      rows: [
        [
          'Technical skills',
          values.noPriorSkills
            ? 'No prior skills selected'
            : values.technicalSkills.join(', ') || 'None selected',
        ],
        ['Soft skills', values.softSkills.join(', ') || 'None selected'],
        ['Proficiency', values.proficiency || 'Not provided'],
      ],
    },
    {
      title: 'Learning preferences',
      step: 3,
      rows: [
        ['Availability', values.availability || 'No preference'],
        ['Format', values.learningFormat || 'No preference'],
        ['Language', values.learningLanguage || 'No preference'],
        ['Duration', values.preparationDuration || 'Flexible'],
      ],
    },
  ]
  return (
    <div className="onboarding-step">
      <div className="onboarding-step-heading">
        <p className="eyebrow">Final review</p>
        <h2>Review your starting point</h2>
        <p>
          Check the details below before continuing. Nothing will be saved in
          this preview.
        </p>
      </div>
      <div className="review-grid">
        {sections.map((section) => (
          <section className="review-section" key={section.title}>
            <div className="review-section-head">
              <h3>{section.title}</h3>
              <button type="button" onClick={() => goTo(section.step)}>
                <Pencil aria-hidden="true" /> Edit
              </button>
            </div>
            <dl>
              {section.rows.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
      <div className="review-disclaimer">
        Self-reported information will guide future personalization. The
        assessment process will determine demonstrated proficiency and actual
        skill gaps.
      </div>
      <button
        type="button"
        className="button button--primary onboarding-submit"
        onClick={onSubmit}
        disabled={submitting}
      >
        {submitting ? 'Preparing preview…' : 'Complete Onboarding Preview'}
      </button>
    </div>
  )
}
