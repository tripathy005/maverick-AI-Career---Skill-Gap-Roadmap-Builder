export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_LENGTH = 128

export function getPasswordChecks(value = '') {
  // Match Python's length and Unicode character categories.
  const length = Array.from(value).length
  return {
    length: length >= PASSWORD_MIN_LENGTH,
    maxLength: length <= PASSWORD_MAX_LENGTH,
    uppercase: /\p{Lu}/u.test(value),
    lowercase: /\p{Ll}/u.test(value),
    number: /\p{Nd}/u.test(value),
    special: /[\p{P}\p{S}]/u.test(value),
  }
}
