import { useId, useRef } from 'react'
import { Search, X } from 'lucide-react'
import './filterControls.css'

export function FilterSearch({ inputRef, label, placeholder, value, onChange }) {
  return (
    <label className="filter-search">
      <Search aria-hidden="true" />
      <span className="sr-only">{label}</span>
      <input ref={inputRef} type="search" value={value} placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)} />
    </label>
  )
}

export function FilterField({ field, value, onChange, optionLabels }) {
  const [key, label, options] = field
  return (
    <label className="filter-field">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(key, event.target.value)}>
        {options.map((option) => <option key={option} value={option}>{optionLabels?.[option] ?? option}</option>)}
      </select>
    </label>
  )
}

export function FilterSheet({ id, dialogRef, title, onApply, onReset, onClose, children }) {
  const titleId = useId()
  const backdropPress = useRef(false)

  function apply(event) {
    event.preventDefault()
    onApply()
    dialogRef.current.close()
  }

  return (
    <dialog
      ref={dialogRef}
      id={id}
      className="filter-sheet"
      aria-labelledby={titleId}
      onClose={onClose}
      onPointerDown={(event) => { backdropPress.current = event.target === event.currentTarget }}
      onClick={(event) => {
        if (backdropPress.current && event.target === event.currentTarget) dialogRef.current.close()
      }}
    >
      <form onSubmit={apply}>
        <header>
          <h3 id={titleId}>{title}</h3>
          <button type="button" className="filter-sheet-close" aria-label="Close filters"
            onClick={() => dialogRef.current.close()}>
            <X aria-hidden="true" />
          </button>
        </header>
        <div className="filter-sheet-body">{children}</div>
        <footer>
          <button type="button" className="button button--secondary" onClick={onReset}>Reset filters</button>
          <button type="submit" className="button button--primary">Apply filters</button>
        </footer>
      </form>
    </dialog>
  )
}
