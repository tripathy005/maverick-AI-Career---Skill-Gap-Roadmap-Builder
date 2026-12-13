import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { toast } from 'sonner'
import { analyzeResume } from '../api/resumeApi.js'

function errorMessage(error) {
  if (axios.isCancel(error) || error?.name === 'AbortError') return ''
  if (error?.code === 'ECONNABORTED')
    return 'The analysis timed out. Please try again.'
  const status = error?.response?.status
  if (status === 400 || status === 415 || status === 422)
    return 'This resume could not be read. Please try a different PDF or DOCX.'
  if (status === 413) return 'This file is too large for the analysis service.'
  if (status === 429)
    return 'The analysis service is busy. Please try again later.'
  if (status === 500 || status === 503)
    return 'The analysis service is temporarily unavailable.'
  if (!error?.response && !error?.message?.includes('invalid response'))
    return 'Could not reach the analysis service. Check your connection and try again.'
  return 'The analysis service returned an invalid response. Please try again.'
}

export function useResumeAnalysis() {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const controller = useRef(null)
  const requestId = useRef(0)

  useEffect(() => () => {
    requestId.current += 1
    if (controller.current) toast.dismiss('resume-analysis')
    controller.current?.abort()
  }, [])

  function reset() {
    requestId.current += 1
    if (controller.current) toast.dismiss('resume-analysis')
    controller.current?.abort()
    controller.current = null
    setLoading(false)
    setResult(null)
    setError('')
  }

  async function analyze(file) {
    if (controller.current) return
    const currentId = ++requestId.current
    const currentController = new AbortController()
    controller.current = currentController
    setLoading(true)
    setError('')
    setResult(null)
    const id = 'resume-analysis'
    toast.loading('Analyzing resume…', { id })
    try {
      const response = await analyzeResume(file, currentController.signal)
      if (requestId.current === currentId) {
        setResult(response)
        if (response.warnings.length) toast.warning('Some analysis results are unavailable.', { id })
        else toast.success('Resume analysis complete.', { id })
      }
    } catch (caught) {
      if (requestId.current === currentId) {
        const message = errorMessage(caught)
        setError(message)
        if (message) toast.error(message, { id })
        else toast.dismiss(id)
      }
    } finally {
      if (requestId.current === currentId) {
        controller.current = null
        setLoading(false)
      }
    }
  }

  return { result, error, loading, analyze, reset }
}
