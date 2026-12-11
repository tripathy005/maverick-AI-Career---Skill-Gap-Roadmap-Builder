import { useState } from 'react'
import {
  initialOnboardingValues,
  careerRolesByDomain,
} from '../data/onboardingOptions.js'
import { validateOnboardingStep } from '../utils/onboardingValidation.js'

export const onboardingSteps = [
  'Education',
  'Career Goal',
  'Existing Skills',
  'Learning Preferences',
  'Review',
]

export function useOnboardingForm() {
  const [values, setValues] = useState(initialOnboardingValues)
  const [step, setStep] = useState(0)
  const [errors, setErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)
  const [submitted, setSubmitted] = useState(false)

  function update(field, value) {
    setValues((current) => {
      const next = { ...current, [field]: value }
      if (
        field === 'careerDomain' &&
        !careerRolesByDomain[value]?.includes(current.targetRole)
      ) {
        next.targetRole = ''
        next.customRole = ''
      }
      if (field === 'noPriorSkills' && value) {
        next.technicalSkills = []
        next.softSkills = []
        next.proficiency = ''
      }
      return next
    })
    setErrors((current) => ({ ...current, [field]: '' }))
  }

  function toggleSkill(field, skill) {
    setValues((current) => ({
      ...current,
      [field]: current[field].includes(skill)
        ? current[field].filter((item) => item !== skill)
        : [...current[field], skill],
      noPriorSkills: false,
    }))
    setErrors((current) => ({ ...current, skills: '' }))
  }

  function validateCurrentStep() {
    const nextErrors = validateOnboardingStep(step, values)
    setErrors(nextErrors)
    return !Object.keys(nextErrors).length
  }

  function next() {
    if (step < onboardingSteps.length - 1 && validateCurrentStep())
      setStep((current) => current + 1)
  }

  function back() {
    setErrors({})
    setStep((current) => Math.max(0, current - 1))
  }

  function goTo(targetStep) {
    if (targetStep < step) {
      setErrors({})
      setStep(targetStep)
    }
  }

  function submitPreview() {
    if (submitting) return
    setSubmitting(true)
    window.setTimeout(() => {
      setSubmitting(false)
      setSubmitted(true)
    }, 350)
  }

  return {
    values,
    step,
    errors,
    submitting,
    submitted,
    update,
    toggleSkill,
    next,
    back,
    goTo,
    validateCurrentStep,
    submitPreview,
  }
}
