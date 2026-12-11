export const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function validateEmail(value) {
  if (!value.trim()) return 'Email address is required.'
  if (!emailPattern.test(value.trim())) return 'Enter a valid email address.'
  return ''
}

export function validatePassword(value) {
  if (!value) return 'Password is required.'
  if (value.length < 8 || !/[A-Za-z]/.test(value) || !/\d/.test(value))
    return 'Use at least 8 characters, including a letter and a number.'
  return ''
}
