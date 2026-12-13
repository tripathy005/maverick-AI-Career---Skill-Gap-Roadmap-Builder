import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import AssessmentSkeleton from '../components/loading/AssessmentSkeleton.jsx'
import { ErrorState } from '../components/portal/DashboardComponents.jsx'
import {
  AssessmentHistory,
  AssessmentInstructions,
  AssessmentPerformance,
  AssessmentResults,
  AssessmentTabs,
  ExamInterface,
  ExamLoading,
  NextAssessmentCard,
} from '../components/assessments/AssessmentComponents.jsx'
import {
  answerQuestion,
  generateAssessment,
  getAssessment,
  getAssessmentResult,
} from '../api/assessmentApi.js'
import {
  useAssessmentOverview,
  useRefreshAssessmentData,
} from '../hooks/useAssessments.js'
import { useAuth } from '../hooks/useAuth.js'
import { useCurrentRoadmap } from '../hooks/useRoadmap.js'
import { getSessionGeneration } from '../utils/session.js'
import { automaticCheckDelays, needsGenerationReconciliation, reconcileAssessment } from '../utils/assessmentRecovery.js'

function errorMessage(error, fallback) {
  if (error?.errorCode === 'GENERATION_IN_PROGRESS') {
    return 'An assessment is already being prepared. We are checking for it now.'
  }
  if (error?.errorCode === 'GENERATION_CONFLICT' || error?.status === 409) {
    return 'The assessment state changed while it was being prepared. We are checking for the latest assessment.'
  }
  if (error?.errorCode === 'AI_UNAVAILABLE' || error?.errorCode === 'AI_GENERATION_FAILED' || error?.status === 503) {
    return 'Assessment generation is temporarily unavailable. Please try again shortly.'
  }
  if (error?.code === 'ECONNABORTED') {
    return 'The request took too long. We are checking whether the assessment was created.'
  }
  if (error?.status === 429 && error.retryAfter && !error.errorCode) {
    return `Too many attempts. Please try again in ${error.retryAfter} seconds.`
  }
  return error?.message || fallback
}

function recoveryFailureMessage(error) {
  if (error?.errorCode === 'AI_UNAVAILABLE' || error?.errorCode === 'AI_GENERATION_FAILED' || error?.status === 503) {
    return 'Assessment generation is temporarily unavailable. You can check for an assessment again or retry when the service is available.'
  }
  return 'Generation status is uncertain. Check assessment status before trying to generate another assessment.'
}

function secondsUntil(expiresAt, now) {
  return Math.max(Math.floor((new Date(expiresAt) - now) / 1000), 0)
}

function firstUnanswered(assessment) {
  const index = assessment.questions.findIndex((question) => !question.answer)
  return index === -1 ? assessment.questions.length - 1 : index
}

// Remaining seconds until the backend expiry time, ticking once a second while an exam is open.
function useExamClock(expiresAt) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!expiresAt) return undefined
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [expiresAt])
  return expiresAt ? secondsUntil(expiresAt, now) : 0
}

function AssessmentWorkspace({ userId }) {
  const overview = useAssessmentOverview(userId)
  const refresh = useRefreshAssessmentData(userId)
  const [tab, setTab] = useState('checkpoint')
  const [mode, setMode] = useState('overview')
  const [showInstructions, setShowInstructions] = useState(false)
  const instructionsOpener = useRef(null)
  const [phase, setPhase] = useState('')
  const [needsStatusCheck, setNeedsStatusCheck] = useState(false)
  const startOperation = useRef(null)
  const questionsReceivedAt = useRef(null)
  const [startError, setStartError] = useState('')
  const [loadingMessage, setLoadingMessage] = useState('')
  const [exam, setExam] = useState(null)
  const [current, setCurrent] = useState(0)
  const [selected, setSelected] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [examError, setExamError] = useState('')
  const [result, setResult] = useState(null)
  const seconds = useExamClock(mode === 'exam' ? exam?.expires_at : null)
  const roadmap = useCurrentRoadmap(userId, {
    enabled: mode === 'results' && Boolean(result?.checkpoint),
  })

  useEffect(() => () => {
    startOperation.current?.abort()
    startOperation.current = null
  }, [])

  useEffect(() => {
    if (mode === 'exam' && questionsReceivedAt.current !== null) {
      performance.measure('assessment: questions received to React commit', {
        start: questionsReceivedAt.current,
      })
      questionsReceivedAt.current = null
    }
  }, [mode, exam])

  function runStartOperation(action) {
    if (startOperation.current) return
    const controller = new AbortController()
    const session = getSessionGeneration()
    const isCurrent = () => !controller.signal.aborted && session === getSessionGeneration()
    startOperation.current = controller
    setStartError('')
    return action(controller.signal, isCurrent).finally(() => {
      if (startOperation.current === controller) startOperation.current = null
      if (isCurrent()) setPhase('')
    })
  }

  async function recoverActiveAssessment(delays, signal, isCurrent) {
    const outcome = await reconcileAssessment({
      delays,
      wait: (delay) => new Promise((resolve) => window.setTimeout(resolve, delay)),
      isCurrent,
      readOverview: () => overview.refetch(),
      readAssessment: (id) => getAssessment(id, signal),
    })
    if (!outcome || !isCurrent()) return
    if (outcome.assessment) acceptAssessment(outcome.assessment, { recovered: true })
    return outcome.overview
  }

  function acceptAssessment(assessment, { recovered = false } = {}) {
    questionsReceivedAt.current = performance.now()
    setShowInstructions(false)
    setNeedsStatusCheck(false)
    openExam(assessment)
    refresh({ includeOverview: !recovered })
  }

  function checkAssessmentStatus() {
    return runStartOperation(async (signal, isCurrent) => {
      setPhase('checking')
      const latest = await recoverActiveAssessment([0], signal, isCurrent)
      if (!latest || !isCurrent()) return
      const canRetry = !latest.isError && !latest.data?.active_assessment_id && latest.data?.can_start
      setNeedsStatusCheck(!canRetry)
      setStartError(canRetry
        ? 'No active assessment was found. You can try again.'
        : 'Assessment availability could not be confirmed. Check again or return to the overview.')
    })
  }

  function openExam(assessment) {
    setExam(assessment)
    setCurrent(firstUnanswered(assessment))
    setSelected(null)
    setExamError('')
    setMode('exam')
  }

  function backToOverview() {
    setMode('overview')
    setExam(null)
    setResult(null)
    setLoadingMessage('')
    refresh()
  }

  function startAssessment() {
    if (needsStatusCheck || !overview.data?.can_start) return
    return runStartOperation(async (signal, isCurrent) => {
      setPhase('preparing')
      const timer = window.setTimeout(() => {
        if (isCurrent()) setPhase('slow')
      }, 15000)
      try {
        const assessment = await generateAssessment(signal)
        if (isCurrent()) acceptAssessment(assessment)
      } catch (error) {
        if (!isCurrent()) return
        window.clearTimeout(timer)
        if (!needsGenerationReconciliation(error)) {
          setStartError(error?.generationFailed
            ? error.message
            : errorMessage(error, 'We could not start your assessment.'))
          return
        }
        setNeedsStatusCheck(true)
        setPhase('checking')
        const latest = await recoverActiveAssessment(automaticCheckDelays, signal, isCurrent)
        if (latest && isCurrent()) {
          setStartError(recoveryFailureMessage(error))
        }
      } finally {
        window.clearTimeout(timer)
      }
    })
  }

  async function resumeAssessment(assessmentId) {
    setMode('loading')
    setLoadingMessage('Loading your assessment…')
    try {
      const assessment = await getAssessment(assessmentId)
      if (assessment.status !== 'in_progress') {
        backToOverview()
        return
      }
      openExam(assessment)
    } catch (error) {
      toast.error(errorMessage(error, 'Could not resume your assessment. Please try again.'))
      backToOverview()
    }
  }

  async function viewResult(assessmentId) {
    setMode('loading')
    setLoadingMessage('Loading your result…')
    try {
      setResult(await getAssessmentResult(assessmentId))
      setMode('results')
    } catch (error) {
      toast.error(errorMessage(error, 'Could not load the result. Please try again.'))
      backToOverview()
    }
  }

  async function submitAnswer() {
    const question = exam.questions[current]
    setSubmitting(true)
    setExamError('')
    try {
      const response = await answerQuestion(
        exam.assessment_id,
        question.question_id,
        selected,
      )
      setExam((value) => ({
        ...value,
        status: response.status,
        questions: value.questions.map((item) =>
          item.question_id === question.question_id
            ? {
                ...item,
                answer: {
                  selected_answer: response.selected_answer,
                  is_correct: response.is_correct,
                  correct_answer: response.correct_answer,
                  explanation: response.explanation,
                },
              }
            : item,
        ),
      }))
      if (response.status === 'completed') refresh()
    } catch (error) {
      if (error.errorCode === 'ALREADY_ANSWERED') {
        await resumeAssessment(exam.assessment_id)
        return
      }
      setExamError(
        errorMessage(error, 'Your answer could not be saved. Please try again.'),
      )
    } finally {
      setSubmitting(false)
    }
  }

  function nextQuestion() {
    if (exam.status === 'completed' || current === exam.questions.length - 1) {
      viewResult(exam.assessment_id)
      return
    }
    setCurrent((value) => value + 1)
    setSelected(null)
    setExamError('')
  }

  if (mode === 'loading') return <ExamLoading message={loadingMessage} />
  if (mode === 'exam' && exam) {
    return (
      <ExamInterface
        assessment={exam}
        current={current}
        selected={selected}
        seconds={seconds}
        submitting={submitting}
        error={
          examError ||
          (seconds === 0 && exam.status !== 'completed'
            ? 'Time is up. This assessment has expired and can no longer be answered.'
            : '')
        }
        onSelect={setSelected}
        onSubmitAnswer={submitAnswer}
        onNext={nextQuestion}
        onExit={backToOverview}
      />
    )
  }
  if (mode === 'results' && result) {
    const checkpoint = roadmap.data?.target_role === result.target_role
      ? roadmap.data.checkpoints.find((item) => item.checkpoint_id === result.checkpoint?.checkpoint_id)
      : undefined
    return (
      <AssessmentResults
        data={result}
        checkpointProgress={roadmap.isFetching ? undefined : checkpoint}
        progressUnavailable={!roadmap.isPending && !roadmap.isFetching}
        onBack={backToOverview}
      />
    )
  }

  const data = overview.data
  if (!data && overview.isError) return <ErrorState onRetry={() => overview.refetch()} />
  if (!data) return <AssessmentSkeleton />

  return (
    <>
      <header className="assessment-page-head">
        <h1>Checkpoint assessments</h1>
        {data.target_role_label && <p>Target role <strong>{data.target_role_label}</strong></p>}
      </header>
      <div className="assessment-overview">
        <AssessmentTabs tab={tab} onTab={setTab} />
        <section
          id="assessment-panel-checkpoint"
          role="tabpanel"
          aria-labelledby="assessment-tab-checkpoint"
          hidden={tab !== 'checkpoint'}
        >
          <NextAssessmentCard
            overview={data}
            onStart={(event) => {
              instructionsOpener.current = event.currentTarget
              if (!needsStatusCheck) setStartError('')
              setShowInstructions(true)
            }}
            onResume={() => resumeAssessment(data.active_assessment_id)}
          />
        </section>
        <section
          id="assessment-panel-history"
          role="tabpanel"
          aria-labelledby="assessment-tab-history"
          hidden={tab !== 'history'}
          tabIndex={0}
        >
          <AssessmentPerformance stats={data.stats} />
          <AssessmentHistory
            records={data.history || []}
            onView={viewResult}
            onResume={resumeAssessment}
          />
        </section>
      </div>
      {showInstructions && (
        <AssessmentInstructions
          overview={data}
          openerRef={instructionsOpener}
            phase={phase}
            needsStatusCheck={needsStatusCheck}
          error={startError}
          onCancel={() => setShowInstructions(false)}
          onStart={startAssessment}
            onCheckStatus={checkAssessmentStatus}
        />
      )}
    </>
  )
}

export default function Assessments() {
  const { user } = useAuth()
  const identity = {
    name: user?.full_name || 'Student',
    initials: (user?.full_name || 'Student')
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase(),
  }
  return (
    <StudentLayout title="Assessments" student={identity}>
      <div className="assessments-page">
        <AssessmentWorkspace key={user?.id} userId={user?.id} />
      </div>
    </StudentLayout>
  )
}
