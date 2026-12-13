export const RESUME_ENDPOINT = '/onboarding/resume/'
export const MAX_DOCUMENT_RESUME_BYTES = 5 * 1024 * 1024
export const PDF_TYPE = 'application/pdf'
export const DOCX_TYPE = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'

export function validateDocumentResume(files) {
  if (files.length !== 1) return 'Select one PDF or DOCX file.'
  const [file] = files
  const extension = /\.(pdf|docx)$/i.exec(file.name)?.[1].toLowerCase()
  if (!extension) return 'Choose a PDF or DOCX file.'
  if (file.size === 0) return 'The file is empty.'
  if (file.size > MAX_DOCUMENT_RESUME_BYTES) return 'Choose a file no larger than 5 MiB.'
  const type = file.type.toLowerCase()
  const accepted = extension === 'pdf' ? [PDF_TYPE] : [DOCX_TYPE, 'application/zip']
  if (type && type !== 'application/octet-stream' && !accepted.includes(type)) {
    return 'The selected file type does not match its extension.'
  }
  return ''
}
