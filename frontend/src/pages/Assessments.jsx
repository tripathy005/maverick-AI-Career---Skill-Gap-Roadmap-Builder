import { useEffect, useState } from 'react'
import { BarChart3, CheckCircle2, Clock3, Target } from 'lucide-react'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import AssessmentSkeleton from '../components/loading/AssessmentSkeleton.jsx'
import {
  ErrorState,
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import {
  AssessmentHistory,
  AssessmentInstructions,
  AssessmentResults,
  AssessmentStatCard,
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

function errorMessage(error, fallback) {
  if (error?.code === 'ECONNABORTED') {
    return 'This took too long. Please try again in a minute.'
  }
  if (error?.status === 429 && error.retryAfter && !error.errorCode) {
    return `Too many attempts. Please try again in ${error.retryAfter} seconds.`
  }
  return error?.message || fallback
}

function secondsUntil(expiresAt, now) {
  return Math.max(Math.floor((new Date(expiresAt) - now) / 1000), 0)
}

function firstUnanswered(assessment) {
  const index = assessment.questions.findIndex((question) => !question.answer)
  return index === -1 ? assessment.questions.length - 1 : index
}

function formatScore(value) {
  if (value === null || value === undefined) return '—'
  return `${Math.round(Number(value) * 10) / 10}%`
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
  const [tab, setTab] = useState('Take Assessment')
  const [mode, setMode] = useState('overview')
  const [showInstructions, setShowInstructions] = useState(false)
  const [starting, setStarting] = useState(false)
  const [startError, setStartError] = useState('')
  const [loadingMessage, setLoadingMessage] = useState('')
  const [exam, setExam] = useState(null)
  const [current, setCurrent] = useState(0)
  const [selected, setSelected] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [examError, setExamError] = useState('')
  const [result, setResult] = useState(null)
  const seconds = useExamClock(mode === 'exam' ? exam?.expires_at : null)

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

  async function startAssessment() {
    setStarting(true)
    setStartError('')
    try {
      const assessment = await generateAssessment()
      setShowInstructions(false)
      openExam(assessment)
      refresh()
    } catch (error) {
      setStartError(
        errorMessage(error, 'We could not start your assessment. Please try again.'),
      )
    } finally {
      setStarting(false)
    }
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
    } catch {
      backToOverview()
    }
  }

  async function viewResult(assessmentId) {
    setMode('loading')
    setLoadingMessage('Loading your result…')
    try {
      setResult(await getAssessmentResult(assessmentId))
      setMode('results')
    } catch {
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

  if (overview.isPending) return <AssessmentSkeleton />
  if (overview.isError) return <ErrorState onRetry={() => overview.refetch()} />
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
    return <AssessmentResults data={result} onBack={backToOverview} />
  }

  const data = overview.data
  const stats = data.stats
  const history = data.history || []
  return (
    <>
      <PageHeader
        eyebrow="Assessments"
        title="Test your skills. Track your growth."
        description="Evaluate your knowledge, identify skill gaps and prepare for your target career."
        action={
          <div className="learning-role-summary">
            <span>Target role</span>
            <strong>{data.target_role_label || 'Not set yet'}</strong>
          </div>
        }
      />
      <section className="assessment-stats-grid">
        <AssessmentStatCard
          icon={CheckCircle2}
          label="Completed assessments"
          value={stats.completed}
          detail="Submitted assessments"
        />
        <AssessmentStatCard
          icon={Target}
          label="Average score"
          value={formatScore(stats.average_score)}
          detail="Across completed assessments"
          tone="orange"
        />
        <AssessmentStatCard
          icon={BarChart3}
          label="Best score"
          value={formatScore(stats.best_score)}
          detail="Your highest result"
        />
        <AssessmentStatCard
          icon={Clock3}
          label="Pending assessments"
          value={stats.in_progress}
          detail="Started but not finished"
          tone="orange"
        />
      </section>
      <SectionCard title="Assessment catalogue" eyebrow="Explore ways to practice">
        <AssessmentTabs
          tab={tab}
          onTab={setTab}
          resultLabel={
            tab === 'Assessment History'
              ? `${history.length} assessment${history.length === 1 ? '' : 's'}`
              : ''
          }
        />
        {tab === 'Assessment History' ? (
          <AssessmentHistory
            records={history}
            onView={viewResult}
            onResume={resumeAssessment}
          />
        ) : (
          <div className="assessment-card-grid">
            <NextAssessmentCard
              overview={data}
              starting={starting}
              onStart={() => {
                setStartError('')
                setShowInstructions(true)
              }}
              onResume={() => resumeAssessment(data.active_assessment_id)}
            />
          </div>
        )}
      </SectionCard>
      {showInstructions && (
        <AssessmentInstructions
          overview={data}
          starting={starting}
          error={startError}
          onCancel={() => setShowInstructions(false)}
          onStart={startAssessment}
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
    <StudentLayout title="Assessments & Mock Tests" student={identity}>
      <div className="assessments-page">
        <AssessmentWorkspace userId={user?.id} />
      </div>
    </StudentLayout>
  )
}
