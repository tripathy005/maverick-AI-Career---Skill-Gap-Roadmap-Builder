import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/apiClient.js'
import { guardDocumentSession, openDocumentDownload } from '../utils/studentDocuments.js'
import { RESUME_ENDPOINT } from '../features/studentProfile/resumeDocument.js'
import { useAuth } from './useAuth.js'

function readResume(data) {
  if (data?.success !== true || typeof data.has_resume !== 'boolean' ||
      (data.has_resume && (typeof data.resume?.original_filename !== 'string' ||
        !Number.isSafeInteger(data.resume.size_bytes) || data.resume.size_bytes < 1 ||
        typeof data.resume.content_type !== 'string' || !Number.isFinite(Date.parse(data.resume.uploaded_at))))) {
    throw new Error('The resume response was invalid.')
  }
  return data.has_resume ? data.resume : null
}

export function useStudentResume() {
  const { status, user } = useAuth()
  const client = useQueryClient()
  const key = ['student-resume', user?.id]
  const profileKey = ['student-profile', user?.id]

  const query = useQuery({
    queryKey: key,
    enabled: status === 'authenticated' && user?.id != null,
    staleTime: 30_000,
    queryFn: async ({ signal }) => readResume((await api.get(RESUME_ENDPOINT, { signal })).data),
  })

  async function save(file) {
    const checkSession = guardDocumentSession()
    await client.cancelQueries({ queryKey: key })
    checkSession()
    const form = new FormData()
    form.append('file', file)
    const { data } = await api.post(RESUME_ENDPOINT, form, { timeout: 65_000 })
    const resume = readResume(data)
    if (!resume) throw new Error('The resume upload could not be confirmed.')
    await sync(resume, checkSession)
  }

  async function remove() {
    const checkSession = guardDocumentSession()
    await client.cancelQueries({ queryKey: key })
    checkSession()
    const { data } = await api.delete(RESUME_ENDPOINT)
    if (data?.success !== true || data.has_resume !== false) throw new Error('The resume removal could not be confirmed.')
    await sync(null, checkSession)
  }

  async function sync(resume, checkSession) {
    checkSession()
    await client.cancelQueries({ queryKey: key })
    checkSession()
    client.setQueryData(key, resume)
    void client.invalidateQueries({ queryKey: profileKey })
  }

  async function download() {
    const checkSession = guardDocumentSession()
    checkSession()
    const { data } = await api.get(`${RESUME_ENDPOINT}download/`)
    checkSession()
    openDocumentDownload(data)
  }

  return { query, save, remove, download }
}
