import { LoaderCircle } from 'lucide-react'

export default function LoadingButton({
  children,
  loading = false,
  disabled = false,
  ...props
}) {
  return (
    <button
      className="button button--primary loading-button"
      disabled={disabled || loading}
      {...props}
    >
      {loading && <LoaderCircle className="loading-icon" aria-hidden="true" />}
      {loading ? 'Please wait…' : children}
    </button>
  )
}
