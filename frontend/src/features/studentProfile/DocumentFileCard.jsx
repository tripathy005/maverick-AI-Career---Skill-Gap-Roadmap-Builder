import { FileText } from 'lucide-react'
import { documentSize } from '../../utils/studentDocuments.js'

export default function DocumentFileCard({ file, format, date, dateLabel, children }) {
  return (
    <div className="student-file-card">
      <div className="student-file-identity">
        <span className="student-file-icon"><FileText size={18} strokeWidth={1.75} aria-hidden="true" /></span>
        <div className="student-file-detail">
          <p className="student-file-name">{file.original_filename}</p>
          <div className="student-file-meta">
            <span>{format} · {documentSize(file.size_bytes)}</span>
            <span>{dateLabel} <time dateTime={date}>{new Date(date).toLocaleDateString()}</time></span>
          </div>
        </div>
      </div>
      {children}
    </div>
  )
}
