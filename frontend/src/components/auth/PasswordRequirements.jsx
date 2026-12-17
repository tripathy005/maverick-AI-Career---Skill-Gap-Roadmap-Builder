import { getPasswordChecks, PASSWORD_MIN_LENGTH } from '../../utils/passwordValidation.js'

const requirements = [
  ['length', `At least ${PASSWORD_MIN_LENGTH} characters`],
  ['uppercase', 'One uppercase letter'],
  ['lowercase', 'One lowercase letter'],
  ['number', 'One number'],
  ['special', 'One special character'],
]

export default function PasswordRequirements({ value }) {
  const checks = getPasswordChecks(value)
  return (
    <ul className="password-requirements" aria-label="Password requirements">
      {requirements.map(([key, label]) => (
        <li key={key} className={checks[key] ? 'is-valid' : ''}>
          <span aria-hidden="true">{checks[key] ? '✓' : '○'}</span>
          {label}
        </li>
      ))}
    </ul>
  )
}
