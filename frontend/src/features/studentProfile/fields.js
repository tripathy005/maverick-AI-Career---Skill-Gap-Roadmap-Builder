const certificationField = {
  name: 'certifications', label: 'Certification names', type: 'list', limit: 50, max: 200, optional: true,
  addLabel: 'Add certification', itemLabel: 'Certification name',
}

export const sections = [
  { title: 'Education', fields: [
    { name: 'current_status', label: 'Current status', type: 'choice' },
    { name: 'qualification', label: 'Qualification', type: 'choice' },
    { name: 'specialization', label: 'Specialization', max: 150 },
    { name: 'college', label: 'College or institution', max: 200, optional: true },
    { name: 'work_experience', label: 'Work experience', type: 'choice' },
  ] },
  { title: 'Career goal', fields: [
    { name: 'career_domain', label: 'Career domain', type: 'choice' },
    { name: 'target_job_role', label: 'Target job role', type: 'choice' },
    { name: 'career_objective', label: 'Career objective', type: 'choice' },
  ] },
  { title: 'Existing skills', fields: [
    { name: 'programming_languages', label: 'Programming languages', type: 'knowledge', limit: 50, max: 80 },
    { name: 'technical_skills', label: 'Technical skills', type: 'knowledge', limit: 50, max: 80 },
    { name: 'tools_and_technologies', label: 'Tools and technologies', type: 'list', limit: 50, max: 80 },
    { name: 'has_previous_projects', label: 'I have previous projects', type: 'boolean' },
    { name: 'projects', label: 'Previous projects', type: 'projects', limit: 20, optional: true },
    certificationField,
  ] },
  { title: 'Learning preferences', fields: [
    { name: 'preparation_duration', label: 'Preparation duration', type: 'choice' },
  ] },
]

export const certificationSection = { title: 'Certifications', fields: [certificationField] }
export const profileSections = sections.map((section) => section.fields.includes(certificationField)
  ? { ...section, fields: section.fields.filter((field) => field !== certificationField) }
  : section).concat(certificationSection)

export function choicesFor(name, options, values) {
  if (name === 'career_domain') return options.career_domains
  if (name === 'target_job_role') {
    return options.career_domains.find(({ value }) => value === values.career_domain)?.roles ?? []
  }
  return options[name] ?? []
}

export function profileChoiceLabel(name, values, options) {
  return choicesFor(name, options, values).find((choice) => choice.value === values[name])?.label || values[name]
}

export function sectionValues(section, profile) {
  return Object.fromEntries(section.fields.map(({ name, type }) => [
    name, profile?.[name] ?? (type === 'boolean' ? false :
      ['knowledge', 'list', 'projects'].includes(type) ? [] : ''),
  ]))
}

export function validationErrors(section, values, options) {
  const errors = {}
  for (const { name, label, type, optional } of section.fields) {
    const value = values[name]
    if (type === 'choice' && !choicesFor(name, options, values).some((option) => option.value === value)) {
      errors[name] = `Choose a value for ${label.toLowerCase()}.`
    } else if (!type && !optional && !value.trim()) {
      errors[name] = `Enter your ${label.toLowerCase()}.`
    } else if (type === 'knowledge' && value.some((entry) => !entry.name.trim() ||
        !options.proficiency.some((option) => option.value === entry.proficiency))) {
      errors[name] = 'Enter a name and proficiency for each item.'
    } else if (type === 'list' && value.some((entry) => !entry.trim())) {
      errors[name] = 'Fill in or remove blank items.'
    } else if (name === 'certifications' &&
      new Set(value.map((entry) => entry.trim().replace(/\s+/g, ' ').toLowerCase())).size !== value.length) {
      errors[name] = 'Certification names must be unique.'
    } else if (type === 'projects' && values.has_previous_projects &&
        (!value.length || value.some((project) => !project.title.trim() ||
          !project.description.trim() || project.technologies_used.some((tool) => !tool.trim())))) {
      errors[name] = 'Add a project title and description. Fill in or remove blank technology items.'
    }
  }
  return errors
}

export function errorText(value) {
  if (typeof value === 'string') return value
  if (Array.isArray(value)) {
    return value.map((item, index) => {
      const message = errorText(item)
      return message && typeof item === 'object' && !Array.isArray(item) ? `Item ${index + 1}: ${message}` : message
    }).filter(Boolean).join(' ')
  }
  if (value && typeof value === 'object') {
    return Object.entries(value).map(([key, item]) => `${key.replaceAll('_', ' ')}: ${errorText(item)}`).join(' ')
  }
  return ''
}
