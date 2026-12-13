import { useId, useRef, useState } from 'react'

export default function DocumentDropzone({
  accept, formatHint, browseLabel = 'Browse files', multiple = false, busy, onSelect, children,
}) {
  const id = useId()
  const picker = useRef(null)
  const [dragging, setDragging] = useState(false)

  function select(files) {
    if (!busy && files?.length) onSelect(Array.from(files))
  }

  return (
    <div className={`student-dropzone${dragging ? ' is-dragging' : ''}`}
      onDragOver={(event) => {
        event.preventDefault()
        if (!busy) setDragging(true)
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false)
      }}
      onDrop={(event) => {
        event.preventDefault()
        setDragging(false)
        select(event.dataTransfer.files)
      }}>
      <input ref={picker} type="file" hidden accept={accept} multiple={multiple} onChange={(event) => {
        select(event.target.files)
        event.target.value = ''
      }} />
      <div className="student-dropzone-prompt">
        <p id={id}>{formatHint}</p>
        <button type="button" className="button button--secondary button--small"
          onClick={() => picker.current?.click()} aria-describedby={id} disabled={busy}>
          {browseLabel}
        </button>
      </div>
      {children}
    </div>
  )
}
