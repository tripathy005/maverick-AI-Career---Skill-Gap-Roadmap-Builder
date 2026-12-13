export const CERTIFICATE_ENDPOINT = '/onboarding/certificates/'
export const MAX_CERTIFICATE_BYTES = 5 * 1024 * 1024
export const MAX_CERTIFICATE_BATCH = 5
export const MAX_CERTIFICATES = 25

const allowed = {
  pdf: 'application/pdf',
  png: 'image/png',
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
}

export const CERTIFICATE_ACCEPT = '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg'
export const certificateFormats = {
  'application/pdf': 'PDF',
  'image/png': 'PNG',
  'image/jpeg': 'JPEG',
}

export function validateCertificateFile(file) {
  const extension = /\.(pdf|png|jpe?g)$/i.exec(file.name)?.[1].toLowerCase()
  if (!extension) return 'Choose a PDF, PNG or JPEG file.'
  if (file.size <= 0) return 'The file is empty.'
  if (file.size > MAX_CERTIFICATE_BYTES) return 'Choose a file no larger than 5 MiB.'
  const type = file.type.toLowerCase()
  if (type && type !== 'application/octet-stream' && type !== allowed[extension]) {
    return 'The file type does not match its extension.'
  }
  return ''
}
