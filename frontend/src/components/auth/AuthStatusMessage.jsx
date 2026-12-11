export default function AuthStatusMessage({ type = 'info', children }) {
  return (
    <div
      className={`auth-status auth-status--${type}`}
      role={type === 'error' ? 'alert' : 'status'}
    >
      {children}
    </div>
  )
}
