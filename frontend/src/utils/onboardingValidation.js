const higherEducation = ['Diploma', 'Undergraduate', 'Postgraduate', 'Graduate']
const currentStudy = ['Diploma', 'Undergraduate', 'Postgraduate']

export function validateOnboardingStep(step, values) {
  const errors = {}
  if (step === 0) {
    if (!values.educationLevel)
      errors.educationLevel = 'Select your current education level.'
    if (
      values.educationLevel === 'Other' &&
      !values.customEducationLevel.trim()
    )
      errors.customEducationLevel = 'Enter your education level.'
    if (higherEducation.includes(values.educationLevel) && !values.degree)
      errors.degree = 'Select your degree or course.'
    if (values.degree === 'Other' && !values.customDegree.trim())
      errors.customDegree = 'Enter your degree or course.'
    if (
      values.specialization === 'Other' &&
      !values.customSpecialization.trim()
    )
      errors.customSpecialization = 'Enter your specialization.'
    if (currentStudy.includes(values.educationLevel) && !values.academicYear)
      errors.academicYear = 'Select your current academic year.'
    if (
      values.educationLevel &&
      values.educationLevel !== 'Higher Secondary' &&
      !values.graduationYear
    )
      errors.graduationYear = 'Select your expected graduation year.'
  }
  if (step === 1) {
    if (!values.careerDomain) errors.careerDomain = 'Select a career domain.'
    if (!values.targetRole)
      errors.targetRole = 'Select a target role or choose Not Decided Yet.'
    if (values.targetRole === 'Other' && !values.customRole.trim())
      errors.customRole = 'Enter your target role.'
    if (!values.experienceLevel)
      errors.experienceLevel = 'Select your current experience level.'
  }
  if (step === 2 && !values.noPriorSkills) {
    if (!values.technicalSkills.length && !values.softSkills.length)
      errors.skills =
        'Select at least one skill, or choose the no prior experience option.'
    if (
      (values.technicalSkills.length || values.softSkills.length) &&
      !values.proficiency
    )
      errors.proficiency = 'Select a self-reported proficiency level.'
  }
  return errors
}
