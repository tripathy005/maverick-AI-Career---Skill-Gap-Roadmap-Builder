export const previewStates = ['existing', 'new', 'loading', 'error', 'empty']

export function getPreviewState() {
  if (!import.meta.env.DEV) return 'existing'
  const value = new URLSearchParams(window.location.search).get('state')
  return previewStates.includes(value) ? value : 'existing'
}
