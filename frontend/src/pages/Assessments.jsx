import { useEffect, useMemo, useState } from 'react'
import { BarChart3, BookOpen, CheckCircle2, Clock3, Target } from 'lucide-react'
import { Link } from 'react-router-dom'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import AssessmentSkeleton from '../components/loading/AssessmentSkeleton.jsx'
import {
  ErrorState,
  PageHeader,
  SectionCard,
} from '../components/portal/DashboardComponents.jsx'
import {
  AssessmentCard,
  AssessmentFilters,
  AssessmentHistory,
  AssessmentInstructions,
  AssessmentNoResults,
  AssessmentResults,
  AssessmentStatCard,
  ExamInterface,
  SubmissionDialog,
} from '../components/assessments/AssessmentComponents.jsx'
import { useAssessmentFilters } from '../hooks/useAssessmentFilters.js'
import { getPreviewState } from '../mocks/previewStates.js'
import { useAuth } from '../hooks/useAuth.js'

function NeutralAssessmentsState() {
  return (
    <>
      <PageHeader
        eyebrow="Student workspace"
        title="Assessments & Mock Tests"
        description="Evaluate your knowledge, identify skill gaps and prepare for your target career."
      />
      <div className="assessment-neutral-banner">
        <span>
          <BarChart3 aria-hidden="true" />
        </span>
        <div>
          <h2>Personalized assessments are not available yet.</h2>
          <p>
            Assessment availability, questions, eligibility, scoring and results
            will appear here after the assessment services are connected. No
            fictional scores are being shown for this account.
          </p>
          <Link
            className="button button--primary button--small"
            to="/onboarding"
          >
            Review Student Onboarding
          </Link>
        </div>
      </div>
      <section className="assessment-stats-grid">
        <AssessmentStatCard
          icon={CheckCircle2}
          label="Completed assessments"
          value="—"
          detail="Not available yet"
        />
        <AssessmentStatCard
          icon={Target}
          label="Average score"
          value="—"
          detail="Not available yet"
          tone="orange"
        />
        <AssessmentStatCard
          icon={BarChart3}
          label="Best score"
          value="—"
          detail="Not available yet"
        />
        <AssessmentStatCard
          icon={Clock3}
          label="Pending assessments"
          value="—"
          detail="Not available yet"
          tone="orange"
        />
      </section>
      <SectionCard title="Assessment categories" eyebrow="What you can expect">
        <div className="assessment-category-grid">
          <article>
            <CheckCircle2 aria-hidden="true" />
            <h3>Initial Skill Assessment</h3>
            <p>
              Establish a baseline after your career profile and eligibility are
              verified.
            </p>
          </article>
          <article>
            <Clock3 aria-hidden="true" />
            <h3>Weekly Reassessment</h3>
            <p>
              Measure demonstrated progress according to backend scheduling
              rules.
            </p>
          </article>
          <article>
            <Target aria-hidden="true" />
            <h3>Job-role Mock Tests</h3>
            <p>
              Practice role-relevant concepts without changing authoritative
              scores.
            </p>
          </article>
          <article>
            <BookOpen aria-hidden="true" />
            <h3>Practice Assignments</h3>
            <p>
              Build practical skills with instructions and future submission
              support.
            </p>
          </article>
        </div>
      </SectionCard>
    </>
  )
}

function AssessmentPreview({ data }) {
  const [records] = useState(data.assessmentCatalog)
  const [selected, setSelected] = useState(null)
  const [mode, setMode] = useState('overview')
  const [questions, setQuestions] = useState([])
  const [examLoading, setExamLoading] = useState(false)
  const [current, setCurrent] = useState(0)
  const [answers, setAnswers] = useState({})
  const [visited, setVisited] = useState(new Set())
  const [marked, setMarked] = useState(new Set())
  const [seconds, setSeconds] = useState(15 * 60)
  const [showSubmit, setShowSubmit] = useState(false)
  const submitOpen = showSubmit || (mode === 'exam' && seconds === 0)
  const {
    filters,
    category,
    filteredRecords,
    activeFilterCount,
    updateFilter,
    setCategory,
    clearFilters,
  } = useAssessmentFilters(records)
  const stats = useMemo(() => {
    const completed = data.assessmentHistory.length
    const scores = data.assessmentHistory.map((record) =>
      Number.parseInt(record.score, 10),
    )
    return {
      completed,
      average: `${Math.round(scores.reduce((sum, value) => sum + value, 0) / scores.length)}%`,
      best: `${Math.max(...scores)}%`,
      pending: records.filter((record) => record.status === 'Available').length,
    }
  }, [data.assessmentHistory, records])

  useEffect(() => {
    if (mode !== 'exam' || examLoading || submitOpen) return undefined
    const timer = window.setInterval(
      () => setSeconds((value) => Math.max(value - 1, 0)),
      1000,
    )
    return () => window.clearInterval(timer)
  }, [examLoading, mode, submitOpen])

  function openInstructions(assessment) {
    setSelected(assessment)
  }

  async function startExam() {
    setExamLoading(true)
    const questionModulePath = '/src/mocks/' + 'assessmentQuestions.js'
    try {
      const module = await import(/* @vite-ignore */ questionModulePath)
      setQuestions(module.demoQuestions)
      setAnswers({})
      setVisited(new Set(['question-1']))
      setMarked(new Set())
      setCurrent(0)
      setSeconds(15 * 60)
      setSelected(null)
      setMode('exam')
    } catch {
      setQuestions([])
    } finally {
      setExamLoading(false)
    }
  }

  function navigateQuestion(index) {
    if (index < 0 || index >= questions.length) return
    setCurrent(index)
    setVisited((value) => new Set(value).add(questions[index].id))
  }

  function submitDemo() {
    setShowSubmit(false)
    setMode('results')
  }

  if (mode === 'exam')
    return (
      <ExamInterface
        assessment={selected}
        questions={questions}
        current={current}
        answers={answers}
        visited={visited}
        marked={marked}
        seconds={seconds}
        loading={examLoading}
        onAnswer={(id, value) =>
          setAnswers((currentAnswers) => ({ ...currentAnswers, [id]: value }))
        }
        onNavigate={navigateQuestion}
        onToggleMarked={(id) =>
          setMarked((value) => {
            const next = new Set(value)
            next.has(id) ? next.delete(id) : next.add(id)
            return next
          })
        }
        onClear={() =>
          setAnswers((currentAnswers) => {
            const next = { ...currentAnswers }
            delete next[questions[current]?.id]
            return next
          })
        }
        onSubmit={() => setShowSubmit(true)}
      />
    )
  if (mode === 'results')
    return (
      <AssessmentResults
        assessment={selected}
        questions={questions}
        answers={answers}
        seconds={seconds}
        onBack={() => {
          setMode('overview')
          setSelected(null)
        }}
      />
    )

  return (
    <>
      <PageHeader
        eyebrow="Development preview"
        title="Test your skills. Track your growth."
        description="Evaluate your knowledge, identify skill gaps and prepare for your target career."
        action={
          <div className="learning-role-summary">
            <span>Example target role</span>
            <strong>{data.assessmentStudent.role}</strong>
          </div>
        }
      />
      <div className="demo-banner">
        <span>Development preview</span> Assessment records and results are
        fictional, held in memory only, and cannot update your student account.
      </div>
      <section className="assessment-stats-grid">
        <AssessmentStatCard
          icon={CheckCircle2}
          label="Completed assessments"
          value={stats.completed}
          detail="Illustrative records"
        />
        <AssessmentStatCard
          icon={Target}
          label="Average score"
          value={stats.average}
          detail="Not an authoritative score"
          tone="orange"
        />
        <AssessmentStatCard
          icon={BarChart3}
          label="Best score"
          value={stats.best}
          detail="Illustrative only"
        />
        <AssessmentStatCard
          icon={Clock3}
          label="Pending assessments"
          value={stats.pending}
          detail="Development preview"
          tone="orange"
        />
      </section>
      <SectionCard
        title="Assessment catalogue"
        eyebrow="Explore ways to practice"
      >
        <AssessmentFilters
          filters={filters}
          category={category}
          activeFilterCount={activeFilterCount}
          resultCount={
            category === 'Assessment History'
              ? data.assessmentHistory.length
              : filteredRecords.length
          }
          onUpdate={updateFilter}
          onCategory={setCategory}
          onClear={clearFilters}
        />
        {category === 'Assessment History' ? (
          <AssessmentHistory records={data.assessmentHistory} />
        ) : filteredRecords.length ? (
          <div className="assessment-card-grid">
            {filteredRecords.map((assessment) => (
              <AssessmentCard
                key={assessment.id}
                assessment={assessment}
                onStart={openInstructions}
              />
            ))}
          </div>
        ) : (
          <AssessmentNoResults onClear={clearFilters} />
        )}
      </SectionCard>
      <SectionCard title="Weekly reassessment" eyebrow="Keep your momentum">
        <div className="weekly-card">
          <div className="weekly-icon">
            <Clock3 aria-hidden="true" />
          </div>
          <div>
            <strong>Sunday reassessment</strong>
            <p>Availability and scheduling are controlled by the backend.</p>
            <small>Previous score is not available for this account.</small>
          </div>
          <button
            type="button"
            className="button button--secondary button--small"
            disabled
          >
            View Assessment
          </button>
        </div>
      </SectionCard>
      {selected && (
        <AssessmentInstructions
          assessment={selected}
          onCancel={() => setSelected(null)}
          onStart={startExam}
        />
      )}
      {submitOpen && (
        <SubmissionDialog
          questions={questions}
          answers={answers}
          marked={marked}
          onCancel={() => setShowSubmit(false)}
          onConfirm={submitDemo}
        />
      )}
    </>
  )
}

export default function Assessments() {
  const { user } = useAuth()
  const state = getPreviewState()
  const [data, setData] = useState(null)
  useEffect(() => {
    if (!import.meta.env.DEV || state !== 'existing') return undefined
    let active = true
    const demoModulePath = '/src/mocks/' + 'assessments.js'
    import(/* @vite-ignore */ demoModulePath)
      .then((module) => {
        if (active) setData(module)
      })
      .catch(() => {
        if (active) setData({ error: true })
      })
    return () => {
      active = false
    }
  }, [state])
  const identity = {
    name: user?.full_name || 'Student',
    initials: (user?.full_name || 'Student')
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase(),
  }
  let content
  if (state === 'loading' || (state === 'existing' && !data))
    content = <AssessmentSkeleton />
  else if (state === 'error' || data?.error)
    content = <ErrorState onRetry={() => window.location.reload()} />
  else if (state === 'empty')
    content = (
      <SectionCard title="Assessments & Mock Tests" eyebrow="Empty state">
        <div className="assessment-inline-empty">
          <BarChart3 aria-hidden="true" />
          <h3>No assessment history available</h3>
          <p>
            Assessment data will appear after the backend confirms eligibility
            and results.
          </p>
        </div>
      </SectionCard>
    )
  else if (state === 'existing') content = <AssessmentPreview data={data} />
  else content = <NeutralAssessmentsState />
  return (
    <StudentLayout
      title="Assessments & Mock Tests"
      student={identity}
      pageState={state}
    >
      <div className="assessments-page">{content}</div>
    </StudentLayout>
  )
}
