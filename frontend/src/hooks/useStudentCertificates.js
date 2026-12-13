import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/apiClient.js'
import { CERTIFICATE_ENDPOINT } from '../features/studentProfile/certificateDocuments.js'
import { guardDocumentSession, openDocumentDownload } from '../utils/studentDocuments.js'
import { useAuth } from './useAuth.js'

const uuidPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

function readDocuments(data) {
  if (data?.success !== true || !Array.isArray(data.certificates) ||
      data.certificates.some((item) => !uuidPattern.test(item?.id) ||
        typeof item.original_filename !== 'string' || typeof item.content_type !== 'string' ||
        !Number.isSafeInteger(item.size_bytes) || item.size_bytes < 1 ||
        !Number.isFinite(Date.parse(item.uploaded_at)))) {
    throw new Error('The certificate response was invalid.')
  }
  return data.certificates
}

function documentPath(id) {
  if (!uuidPattern.test(id)) throw new Error('The certificate identifier was invalid.')
  return `${CERTIFICATE_ENDPOINT}${id}/`
}

export function useStudentCertificates() {
  const { status, user } = useAuth()
  const client = useQueryClient()
  const key = ['student-certificates', user?.id]
  const profileKey = ['student-profile', user?.id]

  const query = useQuery({
    queryKey: key,
    enabled: status === 'authenticated' && user?.id != null,
    staleTime: 30_000,
    queryFn: async ({ signal }) => readDocuments((await api.get(CERTIFICATE_ENDPOINT, { signal })).data),
  })

  async function sync(update, checkSession) {
    checkSession()
    await client.cancelQueries({ queryKey: key })
    checkSession()
    client.setQueryData(key, update)
    void client.invalidateQueries({ queryKey: key })
    void client.invalidateQueries({ queryKey: profileKey })
  }

  async function upload(files) {
    const checkSession = guardDocumentSession()
    checkSession()
    const form = new FormData()
    for (const file of files) form.append('files', file)
    const { data } = await api.post(CERTIFICATE_ENDPOINT, form, { timeout: 120_000 })
    const created = readDocuments(data)
    if (created.length !== files.length) throw new Error('The certificate upload could not be confirmed.')
    const createdIds = new Set(created.map(({ id }) => id))
    await sync((previous = []) => [...created].reverse().concat(
      previous.filter(({ id }) => !createdIds.has(id)),
    ), checkSession)
  }

  async function remove(id) {
    const checkSession = guardDocumentSession()
    checkSession()
    const { data } = await api.delete(documentPath(id))
    if (data?.success !== true) throw new Error('The certificate removal could not be confirmed.')
    await sync((previous = []) => previous.filter((item) => item.id !== id), checkSession)
  }

  async function download(id) {
    const checkSession = guardDocumentSession()
    checkSession()
    const { data } = await api.get(`${documentPath(id)}download/`)
    checkSession()
    openDocumentDownload(data)
  }

  return { query, upload, remove, download }
}
