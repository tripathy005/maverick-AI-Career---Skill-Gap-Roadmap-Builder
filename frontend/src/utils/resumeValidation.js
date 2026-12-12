const allowedTypes = {
  pdf: ['application/pdf'],
  docx: [
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  ],
}

export const MAX_RESUME_BYTES = 5000000

export function validateResumeFile(file, files) {
  if (!file || typeof file.name !== 'string' || !Number.isFinite(file.size))
    return 'Select a PDF or DOCX resume.'
  if (files && files.length > 1) return 'Select one resume at a time.'
  if (file.size <= 0) return 'The selected file is empty.'
  if (file.size > MAX_RESUME_BYTES)
    return 'Resume files must be 5 MB or smaller.'
  const extension = file.name.toLowerCase().split('.').pop()
  if (!allowedTypes[extension])
    return 'Only PDF and DOCX resume files are supported.'
  if (file.type && !allowedTypes[extension].includes(file.type))
    return 'The file type does not match its extension.'
  return ''
}

export function formatFileSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
