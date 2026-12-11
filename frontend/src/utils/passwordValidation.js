export function getPasswordChecks(value = '') {
  return {
    length: value.length >= 12,
    letter: /[A-Za-z]/.test(value),
    number: /\d/.test(value),
  }
}
