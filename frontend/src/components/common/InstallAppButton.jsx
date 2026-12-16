import { Download } from 'lucide-react'
import { useSyncExternalStore } from 'react'
import { toast } from 'sonner'

const changes = new EventTarget()
const standalone = window.matchMedia('(display-mode: standalone)')
let promptEvent = null
let prompting = false
let installed = false

function notifyChange() {
  changes.dispatchEvent(new Event('change'))
}

window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault()
  promptEvent = event
  notifyChange()
})
window.addEventListener('appinstalled', () => {
  installed = true
  promptEvent = null
  notifyChange()
})
standalone.addEventListener?.('change', notifyChange)

function installationInstructions() {
  if (!window.isSecureContext) return ''
  const agent = navigator.userAgent
  if (/iPad|iPhone|iPod/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1)) {
    return 'In Safari, tap Share, then Add to Home Screen. Turn on Open as Web App if offered.'
  }
  if (/Macintosh/.test(agent) && /Version\/[\d.]+.*Safari\//.test(agent)) {
    return 'In Safari, choose File, then Add to Dock.'
  }
  if (/Android|Chrome\/|Edg\//.test(agent)) {
    return 'Open your browser menu and choose Install app or Add to Home Screen if offered.'
  }
  return ''
}

function subscribe(callback) {
  changes.addEventListener('change', callback)
  return () => changes.removeEventListener('change', callback)
}

function installMode() {
  if (installed || standalone.matches || navigator.standalone) return 'hidden'
  if (prompting) return 'busy'
  if (promptEvent) return 'native'
  return installationInstructions() ? 'instructions' : 'hidden'
}

async function install() {
  if (prompting || installMode() === 'hidden') return
  if (!promptEvent) {
    toast.info(installationInstructions(), { id: 'pwa-install', duration: 8000 })
    return
  }

  const pending = promptEvent
  promptEvent = null
  prompting = true
  notifyChange()
  try {
    const choice = await pending.prompt()
    if (choice?.outcome === 'accepted') installed = true
  } catch {
    toast.info(installationInstructions() || 'Open your browser menu to check installation options.', { id: 'pwa-install' })
  } finally {
    prompting = false
    notifyChange()
  }
}

export default function InstallAppButton({ className, portal = false }) {
  const mode = useSyncExternalStore(subscribe, installMode)
  if (mode === 'hidden') return null

  return (
    <button type="button" className={className} aria-label="Install App"
      disabled={mode === 'busy'} onClick={install}>
      {portal && <span className="portal-nav-icon" aria-hidden="true"><Download size={18} /></span>}
      <span>Install App</span>
    </button>
  )
}
