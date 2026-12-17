import { getPasswordChecks, PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from './passwordValidation.js'

export const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function validateEmail(value) {
  if (!value.trim()) return 'Email address is required.'
  if (!emailPattern.test(value.trim())) return 'Enter a valid email address.'
  return ''
}

export function validatePassword(value) {
  if (!value) return 'Password is required.'
  if (value.includes('\0') || /\p{Cs}/u.test(value)) return 'Password contains an invalid character.'
  const checks = getPasswordChecks(value)
  if (!checks.maxLength) return `Use at most ${PASSWORD_MAX_LENGTH} characters.`
  if (Object.values(checks).some((passed) => !passed)) {
    return `Use at least ${PASSWORD_MIN_LENGTH} characters, including an uppercase letter, a lowercase letter, a number, and a special character.`
  }
  return ''
}
