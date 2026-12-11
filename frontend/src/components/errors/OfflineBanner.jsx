import { WifiOff } from 'lucide-react'

export default function OfflineBanner({ online }) {
  if (online) return null
  return (
    <div className="offline-banner" role="status">
      <WifiOff aria-hidden="true" /> You’re currently offline. Some features may
      be unavailable.
    </div>
  )
}
