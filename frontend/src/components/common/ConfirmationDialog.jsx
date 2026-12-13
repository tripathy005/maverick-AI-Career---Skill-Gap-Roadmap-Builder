import { useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

export default function ConfirmationDialog({
  title, description, children, confirmLabel = 'Confirm', cancelLabel = 'Cancel',
  pendingLabel = 'Please wait…', destructive = false, onCancel, onConfirm,
  errorMessage = () => 'The action could not be completed. Try again.', returnFocus, fallbackFocus,
}) {
  const id = useId()
  const dialog = useRef(null)
  const cancel = useRef(null)
  const confirmButton = useRef(null)
  const progress = useRef(null)
  const inFlight = useRef(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const element = dialog.current
    const opener = returnFocus?.current ?? document.activeElement
    const fallback = fallbackFocus?.current
    element.showModal()
    cancel.current.focus()
    return () => {
      element.close()
      const target = opener?.isConnected && !opener.disabled ? opener : fallback
      target?.focus()
    }
  }, [fallbackFocus, returnFocus])

  useEffect(() => {
    const element = dialog.current
    const handleCancel = (event) => {
      event.preventDefault()
      if (!inFlight.current) onCancel()
    }
    element.addEventListener('cancel', handleCancel)
    return () => element.removeEventListener('cancel', handleCancel)
  }, [onCancel])

  async function submit() {
    if (inFlight.current) return
    inFlight.current = true
    setPending(true)
    setError('')
    progress.current.focus()
    try {
      await onConfirm()
      onCancel()
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      inFlight.current = false
      setPending(false)
    }
  }

  function trapFocus(event) {
    if (event.key === 'Escape') {
      event.preventDefault()
      if (!inFlight.current) onCancel()
      return
    }
    if (event.key !== 'Tab') return
    if (inFlight.current) {
      event.preventDefault()
    } else if (event.shiftKey && document.activeElement === cancel.current) {
      event.preventDefault()
      confirmButton.current.focus()
    } else if (!event.shiftKey && document.activeElement === confirmButton.current) {
      event.preventDefault()
      cancel.current.focus()
    }
  }

  return createPortal(
    <dialog ref={dialog} className="app-confirmation" aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-description`} onKeyDown={trapFocus}>
      <h2 id={`${id}-title`} ref={progress} tabIndex={-1}>{title}</h2>
      <div id={`${id}-description`}>
        <p>{description}</p>
        {children}
      </div>
      {error && <p className="app-confirmation-error" role="alert">{error}</p>}
      <div className="app-confirmation-actions" aria-busy={pending}>
        <button ref={cancel} type="button" className="button button--secondary"
          onClick={onCancel} disabled={pending}>{cancelLabel}</button>
        <button ref={confirmButton} type="button"
          className={`button button--primary${destructive ? ' app-confirmation-danger' : ''}`}
          onClick={submit} disabled={pending}>{pending ? pendingLabel : confirmLabel}</button>
      </div>
    </dialog>,
    document.body,
  )
}
