import { useEffect, useRef } from 'react'
import {
  ArrowRight,
  BarChart3,
  Check,
  ClipboardList,
  Clock3,
  GraduationCap,
  LoaderCircle,
  LockKeyhole,
  Timer,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import AuthStatusMessage from '../auth/AuthStatusMessage.jsx'

const ASSESSMENT_TABS = [
  { id: 'checkpoint', label: 'Checkpoint' },
  { id: 'history', label: 'Assessment history' },
]
const OPTION_KEYS = ['A', 'B', 'C', 'D']
const QUESTION_COUNT = 10 // The current generation contract uses a fixed question count.
const STATUS_LABELS = {
  completed: 'Completed',
  in_progress: 'In progress',
  expired: 'Expired',
}

function formatDate(value) {
  return new Date(value).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

function formatScore(value) {
  return value == null ? '—' : new Intl.NumberFormat(undefined, {
    style: 'percent',
    maximumFractionDigits: 2,
  }).format(Number(value) / 100)
}

export function AssessmentTabs({ tab, onTab }) {
  function handleKeyDown(event, index) {
    const destinations = {
      ArrowLeft: (index + ASSESSMENT_TABS.length - 1) % ASSESSMENT_TABS.length,
      ArrowRight: (index + 1) % ASSESSMENT_TABS.length,
      Home: 0,
      End: ASSESSMENT_TABS.length - 1,
    }
    if (!Object.hasOwn(destinations, event.key)) return
    event.preventDefault()
    const destination = ASSESSMENT_TABS[destinations[event.key]].id
    onTab(destination)
    document.getElementById(`assessment-tab-${destination}`)?.focus()
  }

  return (
    <div className="assessment-tabs" role="tablist" aria-label="Assessment sections">
      {ASSESSMENT_TABS.map(({ id, label }, index) => (
        <button
          key={id}
          id={`assessment-tab-${id}`}
          type="button"
          role="tab"
          aria-selected={tab === id}
          aria-controls={`assessment-panel-${id}`}
          tabIndex={tab === id ? 0 : -1}
          onKeyDown={(event) => handleKeyDown(event, index)}
          onClick={() => onTab(id)}
        >
          {label}
        </button>
      ))}
    </div>
  )
}

const BLOCKED = {
  ONBOARDING_REQUIRED: {
    text: 'Complete your onboarding profile to unlock assessments.',
    to: '/onboarding',
    action: 'Complete Onboarding',
  },
  ROADMAP_REQUIRED: {
    text: 'Create a roadmap to start practicing its checkpoints.',
    to: '/dashboard',
    action: 'Create Career Roadmap',
  },
  ROADMAP_COMPLETED: {
    text: 'You have completed every checkpoint in your roadmap.',
  },
}

function blockedText(overview) {
  if (overview.blocked_reason === 'DAILY_ASSESSMENT_LIMIT_REACHED') {
    const next = overview.daily_usage?.reset_at
    return `You have used all your attempts for today.${
      next ? ` Next available ${new Date(next).toLocaleString()}.` : ''
    }`
  }
  return BLOCKED[overview.blocked_reason]?.text || ''
}

function AssessmentFact({ label, value, detail }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}{detail && <span>{detail}</span>}</dd>
    </div>
  )
}

export function NextAssessmentCard({ overview, onStart, onResume }) {
  const resumable = Boolean(overview.active_assessment_id)
  const active = overview.history?.find((record) => record.assessment_id === overview.active_assessment_id)
  const blocked = !resumable && !overview.can_start
  const checkpoint = overview.checkpoint
  const assessmentCheckpoint = resumable ? active?.checkpoint : checkpoint
  const title = assessmentCheckpoint?.title || 'Checkpoint assessment'
  const matchesRoadmap = Boolean(checkpoint && assessmentCheckpoint?.checkpoint_id === checkpoint.checkpoint_id)
  const difficulty = resumable
    ? active && { level: active.difficulty_level, label: active.difficulty_label }
    : overview.next_difficulty
  const usage = overview.daily_usage
  const guidance = BLOCKED[overview.blocked_reason]
  const topics = matchesRoadmap ? checkpoint.topics : undefined

  return (
    <article className="assessment-card">
      <div className="assessment-card-main">
        <p className="assessment-kicker">
          <GraduationCap aria-hidden="true" />
          {matchesRoadmap ? 'Active roadmap checkpoint' : 'Checkpoint assessment'}
        </p>
        <h2>{title}</h2>
        {checkpoint && !matchesRoadmap && (
          <p>Active roadmap checkpoint: {checkpoint.title}</p>
        )}
        <p className="assessment-card-description">
          {blocked
            ? blockedText(overview)
            : resumable
              ? 'Pick up where you left off before the assessment expires.'
              : 'Practice this checkpoint with one question at a time.'}
        </p>
        {topics?.length > 0 && (
          <ul className="assessment-skills" aria-label="Checkpoint topics">
            {topics.slice(0, 8).map((topic) => <li key={topic}>{topic}</li>)}
          </ul>
        )}
      </div>
      <div className="assessment-card-aside">
        <span className={`assessment-status assessment-status--${resumable ? 'in_progress' : blocked ? 'expired' : 'available'}`}>
          {resumable ? 'In progress' : blocked ? 'Unavailable' : 'Ready to start'}
        </span>
        <dl className="assessment-facts">
          {difficulty && (
            <AssessmentFact label="Difficulty" value={`Level ${difficulty.level}`} detail={difficulty.label} />
          )}
          {usage && (
            <AssessmentFact label="Attempts left today" value={`${usage.tests_remaining} of ${usage.daily_limit}`} />
          )}
        </dl>
      </div>
      {(!blocked || guidance?.to) && (
        <div className="assessment-card-controls">
          {blocked ? (
            <Link className="button button--primary assessment-card-action" to={guidance.to}>
              {guidance.action}<ArrowRight aria-hidden="true" />
            </Link>
          ) : (
            <button
              type="button"
              className="button button--primary assessment-card-action"
              onClick={resumable ? onResume : onStart}
            >
              {resumable ? 'Resume Assessment' : 'Start Assessment'}
              <ArrowRight aria-hidden="true" />
            </button>
          )}
        </div>
      )}
    </article>
  )
}

export function AssessmentPerformance({ stats }) {
  return (
    <dl className="assessment-stats-grid" aria-label="Assessment performance">
      <AssessmentFact label="Completed" value={stats.completed} />
      <AssessmentFact label="Average score" value={formatScore(stats.average_score)} />
      <AssessmentFact label="Best score" value={formatScore(stats.best_score)} />
      <AssessmentFact label="In progress" value={stats.in_progress} />
    </dl>
  )
}

export function AssessmentHistory({ records, onView, onResume }) {
  if (!records.length) {
    return (
      <div className="assessment-inline-empty">
        <BarChart3 aria-hidden="true" />
        <h3>No assessment history yet</h3>
        <p>Started assessments and completed results will appear here.</p>
      </div>
    )
  }

  return (
    <ul className="assessment-history" aria-label="Recent assessments">
      {records.map((record) => {
        const title = record.checkpoint?.title || 'Role assessment'
        const date = record.submitted_at || record.created_at
        return (
          <li key={record.assessment_id}>
            <div className="assessment-history-title">
              <h3>{title}</h3>
              <p>
                Level {record.difficulty_level} · {record.difficulty_label}
                {record.target_role_label && ` · ${record.target_role_label}`}
              </p>
            </div>
            <div className="assessment-history-meta">
              {date && <time dateTime={date}>{formatDate(date)}</time>}
              <span className={`assessment-status assessment-status--${record.status}`}>
                {STATUS_LABELS[record.status] || record.status}
              </span>
              {record.score_percentage != null && (
                <strong aria-label={`Score ${formatScore(record.score_percentage)}`}>
                  {formatScore(record.score_percentage)}
                </strong>
              )}
            </div>
            {record.status === 'completed' && (
              <button
                type="button"
                className="button button--secondary button--small"
                aria-label={`View result for ${title}, level ${record.difficulty_level}`}
                onClick={() => onView(record.assessment_id)}
              >
                View result <ArrowRight aria-hidden="true" />
              </button>
            )}
            {record.status === 'in_progress' && (
              <button
                type="button"
                className="button button--secondary button--small"
                aria-label={`Resume assessment for ${title}, level ${record.difficulty_level}`}
                onClick={() => onResume(record.assessment_id)}
              >
                Resume <ArrowRight aria-hidden="true" />
              </button>
            )}
          </li>
        )
      })}
    </ul>
  )
}

const GENERATION_MESSAGES = {
  preparing: 'Generating questions for this checkpoint',
  slow: 'Question generation is taking longer than expected',
  checking: 'Checking assessment availability',
}

export function AssessmentInstructions({ overview, openerRef, onCancel, onStart, onCheckStatus, phase, needsStatusCheck, error }) {
  const dialog = useRef(null)
  const title = useRef(null)
  const generation = useRef(null)
  const startButton = useRef(null)
  const checkButton = useRef(null)
  const busy = Boolean(phase)
  const canStart = overview.can_start && !needsStatusCheck
  const usage = overview.daily_usage
  const difficulty = overview.next_difficulty

  useEffect(() => {
    const element = dialog.current
    const opener = openerRef.current
    element.showModal()
    title.current.focus()
    return () => {
      element.close()
      if (opener?.isConnected) opener.focus()
    }
  }, [openerRef])

  useEffect(() => {
    if (busy) generation.current?.focus()
    else if (needsStatusCheck) checkButton.current?.focus()
    else if (error) (canStart ? startButton.current : title.current)?.focus()
  }, [busy, canStart, needsStatusCheck, error])

  return (
    <dialog
      ref={dialog}
      className="assessment-dialog"
      aria-labelledby="assessment-instructions-title"
      closedby={busy ? 'none' : 'closerequest'}
      onKeyDown={(event) => {
        if (busy && event.key === 'Escape') event.preventDefault()
      }}
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onCancel()
      }}
    >
      <div className="assessment-dialog-head">
        <div>
          <p className="assessment-kicker">Before you start</p>
          <h2 id="assessment-instructions-title" ref={title} tabIndex={-1}>
            {overview.checkpoint?.title || 'Checkpoint assessment'}
          </h2>
        </div>
        <button
          type="button"
          className="assessment-dialog-close"
          aria-label="Close instructions"
          onClick={onCancel}
          disabled={busy}
        >
          <X aria-hidden="true" />
        </button>
      </div>
      <div className="assessment-dialog-body">
        <dl className="assessment-facts">
          <AssessmentFact label="Questions" value={QUESTION_COUNT} />
          {difficulty && (
            <AssessmentFact label="Difficulty" value={`Level ${difficulty.level}`} detail={difficulty.label} />
          )}
          {usage && <AssessmentFact label="Attempts left" value={usage.tests_remaining} />}
        </dl>
        {busy ? (
          <div ref={generation} tabIndex={-1} className="assessment-generation">
            <LoaderCircle aria-hidden="true" />
            <span role="status">{GENERATION_MESSAGES[phase]}</span>
          </div>
        ) : (
          <ul className="instruction-list">
            <li><ClipboardList aria-hidden="true" /><span>Answer one question at a time.</span></li>
            <li><LockKeyhole aria-hidden="true" /><span>Submitting locks your answer and reveals the correct answer and explanation.</span></li>
            <li><Clock3 aria-hidden="true" /><span>Starting uses one daily attempt. You can resume before the time limit expires.</span></li>
          </ul>
        )}
        {error && <AuthStatusMessage type="error">{error}</AuthStatusMessage>}
      </div>
      <div className="assessment-dialog-actions">
        <button type="button" className="button button--secondary" onClick={onCancel} disabled={busy}>
          Cancel
        </button>
        {needsStatusCheck ? (
          <button ref={checkButton} type="button" className="button button--primary" onClick={onCheckStatus} disabled={busy}>
            Check assessment status
          </button>
        ) : (
          <button
            ref={startButton}
            type="button"
            className="button button--primary"
            onClick={onStart}
            disabled={busy || !canStart}
            aria-busy={busy}
          >
            Start Assessment
            {!busy && <ArrowRight aria-hidden="true" />}
          </button>
        )}
      </div>
    </dialog>
  )
}

function QuestionPalette({ questions, current }) {
  return (
    <aside className="question-palette" aria-labelledby="question-index-title">
      <h3 id="question-index-title">Question index</h3>
      <ol className="palette-grid">
        {questions.map((question, index) => {
          const status = question.answer ? (question.answer.is_correct ? 'correct' : 'incorrect') : 'unanswered'
          return (
            <li
              key={question.question_id}
              className={`palette-item palette-item--${status}`}
              aria-current={index === current ? 'step' : undefined}
            >
              <span className="sr-only">Question </span>{index + 1}
              <span className="sr-only">, {status}</span>
            </li>
          )
        })}
      </ol>
      <ul className="palette-legend" aria-label="Question index legend">
        <li><span className="palette-item palette-item--correct" /> Correct</li>
        <li><span className="palette-item palette-item--incorrect" /> Incorrect</li>
        <li><span className="palette-item palette-item--unanswered" /> Unanswered</li>
      </ul>
    </aside>
  )
}

function ExamTimer({ seconds }) {
  const minutes = Math.floor(seconds / 60).toString().padStart(2, '0')
  const remainder = (seconds % 60).toString().padStart(2, '0')
  return (
    <div className="exam-timer">
      <Timer aria-hidden="true" />
      <div>
        <span>Time left</span>
        <strong role="timer" aria-label={`${minutes} minutes ${remainder} seconds remaining`}>
          {minutes}:{remainder}
        </strong>
      </div>
    </div>
  )
}

function AnswerOption({ optionKey, question, selected, onSelect }) {
  const answer = question.answer
  const chosen = (answer ? answer.selected_answer : selected) === optionKey
  const correct = answer?.correct_answer === optionKey
  const state = answer
    ? (correct ? 'correct' : chosen ? 'wrong' : '')
    : (chosen ? 'selected' : '')
  return (
    <label className={`answer-option${state ? ` is-${state}` : ''}`}>
      <input
        type="radio"
        name={question.question_id}
        checked={chosen}
        onChange={() => onSelect(optionKey)}
      />
      <span className="answer-option-key" aria-hidden="true">{optionKey}</span>
      <span className="answer-option-text">
        {question.options[optionKey]}
        {answer && (chosen || correct) && (
          <small>
            {chosen && correct ? 'Your answer · Correct' : correct ? 'Correct answer' : 'Your answer · Incorrect'}
          </small>
        )}
      </span>
    </label>
  )
}

export function ExamInterface({
  assessment,
  current,
  selected,
  seconds,
  submitting,
  error,
  onSelect,
  onSubmitAnswer,
  onNext,
  onExit,
}) {
  const questions = assessment.questions
  const question = questions[current]
  const answer = question.answer
  const isLast = current === questions.length - 1
  const answeredCount = questions.filter((item) => item.answer).length
  const questionTitle = useRef(null)
  const nextButton = useRef(null)

  useEffect(() => {
    questionTitle.current?.focus()
  }, [question.question_id])

  useEffect(() => {
    if (answer && !submitting) nextButton.current?.focus({ preventScroll: true })
  }, [answer, submitting])

  return (
    <section className="exam-shell" aria-labelledby="exam-title">
      <div className="exam-header">
        <div className="exam-title-row">
          <div>
            <p className="assessment-kicker">Level {assessment.difficulty_level} · {assessment.difficulty_label}</p>
            <h2 id="exam-title">{assessment.checkpoint?.title || 'Checkpoint assessment'}</h2>
          </div>
          <ExamTimer seconds={seconds} />
        </div>
        <div className="exam-progress">
          <div>
            <strong>Question {current + 1} of {questions.length}</strong>
            <span>{answeredCount} of {questions.length} answered</span>
          </div>
          <progress aria-label="Questions answered" value={answeredCount} max={questions.length} />
        </div>
      </div>
      <div className="exam-layout">
        <div className="exam-question">
          <p className="exam-question-topic">{question.topic || question.skill}</p>
          <h3 ref={questionTitle} tabIndex={-1}>
            <span className="sr-only">Question {current + 1}. </span>
            {question.question_text}
          </h3>
          <fieldset disabled={Boolean(answer) || submitting}>
            <legend className="sr-only">Choose one answer</legend>
            {OPTION_KEYS.map((key) => (
              <AnswerOption key={key} optionKey={key} question={question} selected={selected} onSelect={onSelect} />
            ))}
          </fieldset>
          {answer && (
            <div className={`exam-feedback exam-feedback--${answer.is_correct ? 'correct' : 'wrong'}`} role="status">
              <strong>{answer.is_correct ? <Check aria-hidden="true" /> : <X aria-hidden="true" />}
                {answer.is_correct ? 'Correct' : 'Incorrect'}
              </strong>
              {answer.correct_answer && (
                <p>Correct answer: {answer.correct_answer}. {question.options[answer.correct_answer]}</p>
              )}
              {answer.explanation && <p>{answer.explanation}</p>}
            </div>
          )}
          {error && <AuthStatusMessage type="error">{error}</AuthStatusMessage>}
          <div className="exam-actions">
            {!answer ? (
              <button
                type="button"
                className="button button--primary"
                onClick={onSubmitAnswer}
                disabled={!selected || submitting}
                aria-busy={submitting}
              >
                {submitting ? 'Submitting…' : 'Submit Answer'}
              </button>
            ) : (
              <button ref={nextButton} type="button" className="button button--primary" onClick={onNext}>
                {isLast ? 'View Results' : 'Next Question'} <ArrowRight aria-hidden="true" />
              </button>
            )}
            <button type="button" className="button button--secondary" onClick={onExit} disabled={submitting}>
              Save and exit
            </button>
          </div>
        </div>
        <QuestionPalette questions={questions} current={current} />
      </div>
    </section>
  )
}

export function ExamLoading({ message }) {
  return (
    <div className="assessment-generation" role="status">
      <LoaderCircle aria-hidden="true" />
      <span>{message}</span>
    </div>
  )
}

export function AssessmentResults({ data, checkpointProgress, progressUnavailable, onBack }) {
  const { result, answer_review: review } = data
  const skills = [...new Set(review.map((item) => item.skill))]
  const topicsToReview = [...new Set(review.filter((item) => !item.is_correct).map((item) => item.topic || item.skill))]
  const title = useRef(null)

  useEffect(() => {
    title.current?.focus()
  }, [])

  return (
    <section className="assessment-results" aria-labelledby="results-title">
      <div className="assessment-results-head">
        <p className="assessment-kicker">Assessment complete</p>
        <h2 id="results-title" ref={title} tabIndex={-1}>{data.checkpoint?.title || 'Assessment result'}</h2>
        <p>Level {data.difficulty_level}{data.target_role_label && ` · ${data.target_role_label}`}</p>
      </div>
      <div className="results-overview">
        <div className="results-score">
          <span>Assessment score</span>
          <strong>{formatScore(result.score_percentage)}</strong>
        </div>
        <dl className="results-summary">
          <AssessmentFact label="Correct answers" value={result.correct_answers} />
          <AssessmentFact label="Incorrect answers" value={result.incorrect_answers} />
          <AssessmentFact label="Total questions" value={result.total_questions} />
          <AssessmentFact label="Career growth points" value={Number(result.growth_points_awarded)} />
        </dl>
      </div>
      <div className="results-grid">
        <section>
          <h3>Performance by skill</h3>
          <dl className="result-skills">
            {skills.map((skill) => {
              const items = review.filter((item) => item.skill === skill)
              const correct = items.filter((item) => item.is_correct).length
              return (
                <div key={skill}>
                  <dt>{skill}</dt><dd>{correct} of {items.length} correct</dd>
                </div>
              )
            })}
          </dl>
          {topicsToReview.length > 0 && (
            <>
              <h4>Topics to review</h4>
              <ul className="assessment-skills">
                {topicsToReview.map((topic) => <li key={topic}>{topic}</li>)}
              </ul>
            </>
          )}
        </section>
        {data.checkpoint && (
          <section>
            <h3>Roadmap checkpoint progress</h3>
            {checkpointProgress ? (
              <>
                <p>{checkpointProgress.qualifying_days} of {checkpointProgress.duration_days} qualifying days</p>
                <progress
                  aria-label="Roadmap checkpoint completion"
                  value={Number(checkpointProgress.progress_percentage)}
                  max={100}
                />
                {checkpointProgress.status === 'completed' && <p>Checkpoint completed</p>}
              </>
            ) : (
              <p role="status">{progressUnavailable ? 'Current checkpoint progress is unavailable.' : 'Loading checkpoint progress…'}</p>
            )}
            <Link className="button button--secondary button--small" to="/dashboard">
              View Roadmap <ArrowRight aria-hidden="true" />
            </Link>
          </section>
        )}
      </div>
      <div className="results-actions">
        <button type="button" className="button button--primary" onClick={onBack}>
          Return to Assessments
        </button>
        <Link className="button button--secondary" to="/learning">
          View Learning Resources <ArrowRight aria-hidden="true" />
        </Link>
      </div>
    </section>
  )
}
