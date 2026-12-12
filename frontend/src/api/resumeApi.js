import { atsApi } from './atsApiClient.js'

function upload(file) {
  const body = new FormData()
  body.append('file', file)
  return body
}

export async function checkApiHealth(signal) {
  const { data } = await atsApi.get('/health', { signal })
  return data
}

export async function parseResume(file, signal) {
  const { data } = await atsApi.post('/import-cv', upload(file), { signal })
  if (
    !data ||
    typeof data !== 'object' ||
    !data.cv ||
    typeof data.cv !== 'object'
  ) {
    throw new Error('The resume parser returned an invalid response.')
  }
  return data
}

export async function checkATSScore(file, signal) {
  const { data } = await atsApi.post('/score-cv', upload(file), { signal })
  if (
    !data ||
    typeof data.score !== 'number' ||
    !Number.isFinite(data.score) ||
    data.score < 0 ||
    data.score > 100
  ) {
    throw new Error('The ATS checker returned an invalid response.')
  }
  return data
}

export async function analyzeResume(file, signal) {
  const [parsed, scored] = await Promise.allSettled([
    parseResume(file, signal),
    checkATSScore(file, signal),
  ])
  if (signal?.aborted) throw new DOMException('Cancelled', 'AbortError')
  if (parsed.status === 'rejected' && scored.status === 'rejected') {
    throw scored.reason
  }
  return {
    parsed: parsed.status === 'fulfilled' ? parsed.value : null,
    scored: scored.status === 'fulfilled' ? scored.value : null,
    warnings: [
      ...(parsed.status === 'rejected'
        ? ['Resume details could not be extracted.']
        : []),
      ...(scored.status === 'rejected'
        ? ['ATS scoring is currently unavailable.']
        : []),
    ],
  }
}
