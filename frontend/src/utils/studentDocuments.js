import { getSessionGeneration, isSessionChanging } from './session.js'

export function guardDocumentSession() {
  const generation = getSessionGeneration()
  return () => {
    if (generation !== getSessionGeneration() || isSessionChanging()) {
      throw new Error('The session changed.')
    }
  }
}

export function documentSize(bytes) {
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(2)} MiB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KiB`
  return `${bytes} B`
}

export function openDocumentDownload(data) {
  if (data?.success !== true || typeof data.url !== 'string' || !(data.expires_in > 0)) {
    throw new Error('The download link was unavailable.')
  }
  const url = new URL(data.url)
  if (url.protocol !== 'https:' || url.username || url.password) throw new Error('The download link was invalid.')
  const link = document.createElement('a')
  link.href = url.href
  link.target = '_blank'
  link.rel = 'noopener noreferrer'
  document.body.append(link)
  link.click()
  link.remove()
}
