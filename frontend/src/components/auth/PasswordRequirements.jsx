import { getPasswordChecks } from '../../utils/passwordValidation.js'

const requirements = [
  ['length', 'At least 12 characters'],
  ['letter', 'One letter'],
  ['number', 'One number'],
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
