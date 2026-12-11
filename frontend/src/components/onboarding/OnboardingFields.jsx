import { Check, Plus, X } from 'lucide-react'
import { useState } from 'react'

export function SelectField({
  id,
  label,
  value,
  onChange,
  options,
  error,
  placeholder = 'Select an option',
  hint,
}) {
  return (
    <div className="onboarding-field">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={Boolean(error)}
        aria-describedby={
          error ? `${id}-error` : hint ? `${id}-hint` : undefined
        }
      >
        <option value="">{placeholder}</option>
        {options.map((option) => (
          <option value={option} key={option}>
            {option}
          </option>
        ))}
      </select>
      {hint && !error && (
        <small id={`${id}-hint`} className="field-hint">
          {hint}
        </small>
      )}
      {error && (
        <small id={`${id}-error`} className="field-error" role="alert">
          {error}
        </small>
      )}
    </div>
  )
}

export function FormInput({
  id,
  label,
  value,
  onChange,
  error,
  placeholder,
  hint,
  ...props
}) {
  return (
    <div className="onboarding-field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        aria-invalid={Boolean(error)}
        aria-describedby={
          error ? `${id}-error` : hint ? `${id}-hint` : undefined
        }
        {...props}
      />
      {hint && !error && (
        <small id={`${id}-hint`} className="field-hint">
          {hint}
        </small>
      )}
      {error && (
        <small id={`${id}-error`} className="field-error" role="alert">
          {error}
        </small>
      )}
    </div>
  )
}

export function ChoiceCards({
  label,
  options,
  value,
  onChange,
  error,
  columns = 2,
}) {
  return (
    <fieldset className={`choice-group choice-group--${columns}`}>
      <legend>{label}</legend>
      <div className="choice-grid">
        {options.map((option) => (
          <button
            type="button"
            key={option}
            className={`choice-card ${value === option ? 'is-selected' : ''}`}
            aria-pressed={value === option}
            onClick={() => onChange(option)}
          >
            <span className="choice-indicator" aria-hidden="true">
              {value === option ? <Check /> : ''}
            </span>
            {option}
          </button>
        ))}
      </div>
      {error && (
        <small className="field-error" role="alert">
          {error}
        </small>
      )}
    </fieldset>
  )
}

export function SearchableSkillPicker({
  selected,
  options,
  onToggle,
  onCustomAdd,
  error,
}) {
  const [query, setQuery] = useState('')
  const filtered = options
    .filter(
      (skill) =>
        skill.toLowerCase().includes(query.toLowerCase()) &&
        !selected.includes(skill),
    )
    .slice(0, 8)
  function addCustom(event) {
    if (event.key === 'Enter' && query.trim()) {
      event.preventDefault()
      onCustomAdd(query.trim())
      setQuery('')
    }
  }
  return (
    <div className="onboarding-field skill-picker">
      <label htmlFor="skill-search">Technical skills</label>
      <input
        id="skill-search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={addCustom}
        placeholder="Search or type a custom skill"
        aria-describedby="skill-help"
      />
      {query && (
        <div
          className="skill-results"
          role="listbox"
          aria-label="Skill suggestions"
        >
          {filtered.map((skill) => (
            <button
              type="button"
              role="option"
              aria-selected="false"
              key={skill}
              onClick={() => {
                onToggle(skill)
                setQuery('')
              }}
            >
              {skill}
            </button>
          ))}
          <button
            type="button"
            className="custom-skill-option"
            onClick={() => {
              onCustomAdd(query.trim())
              setQuery('')
            }}
          >
            <Plus aria-hidden="true" /> Add “{query}”
          </button>
        </div>
      )}
      <small id="skill-help" className="field-hint">
        Self-reported skills are not verified assessment results. Press Enter to
        add a custom skill.
      </small>
      <div className="skill-chips">
        {selected.map((skill) => (
          <span key={skill}>
            {skill}
            <button
              type="button"
              aria-label={`Remove ${skill}`}
              onClick={() => onToggle(skill)}
            >
              <X aria-hidden="true" />
            </button>
          </span>
        ))}
      </div>
      {error && (
        <small className="field-error" role="alert">
          {error}
        </small>
      )}
    </div>
  )
}
