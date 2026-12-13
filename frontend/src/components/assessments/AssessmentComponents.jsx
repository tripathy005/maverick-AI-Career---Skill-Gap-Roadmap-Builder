import {
  ArrowRight,
  BarChart3,
  Check,
  CircleAlert,
  Clock3,
  Filter,
  GraduationCap,
  RotateCcw,
  Timer,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import AuthStatusMessage from '../auth/AuthStatusMessage.jsx'

const ASSESSMENT_TABS = ['Take Assessment', 'Assessment History']
const OPTION_KEYS = ['A', 'B', 'C', 'D']
const STATUS_LABELS = {
  completed: 'Completed',
  in_progress: 'In progress',
  expired: 'Expired',
}

function formatDate(value) {
  if (!value) return '—'
  return new Date(value).toLocaleDateString(undefined, {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function formatScore(value) {
  if (value === null || value === undefined) return '—'
  const number = Math.round(Number(value) * 10) / 10
  return `${number}%`
}

export function AssessmentStatCard({
  icon: Icon,
  label,
  value,
  detail,
  tone = 'blue',
}) {
  return (
    <article className="assessment-stat-card">
      <span className={`assessment-stat-icon assessment-stat-icon--${tone}`}>
        <Icon aria-hidden="true" />
      </span>
      <div>
        <p>{label}</p>
        <strong>{value}</strong>
        <small>{detail}</small>
      </div>
    </article>
  )
}

export function AssessmentTabs({ tab, onTab, resultLabel }) {
  return (
    <div className="assessment-filter-panel">
      <div
        className="assessment-tabs"
        role="tablist"
        aria-label="Assessment sections"
      >
        {ASSESSMENT_TABS.map((item) => (
          <button
            key={item}
            type="button"
            role="tab"
            aria-selected={tab === item}
            className={tab === item ? 'is-active' : ''}
            onClick={() => onTab(item)}
          >
            {item}
          </button>
        ))}
      </div>
      {resultLabel && (
        <p className="assessment-result-count">
          <Filter aria-hidden="true" /> {resultLabel}
        </p>
      )}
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
    text: 'Create your career roadmap first. Assessments follow your active roadmap checkpoint.',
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
    return `You have used all ${overview.daily_usage?.daily_limit} assessments for today.${
      next ? ` Next available ${new Date(next).toLocaleString()}.` : ''
    }`
  }
  return BLOCKED[overview.blocked_reason]?.text || ''
}

export function NextAssessmentCard({ overview, onStart, onResume, starting }) {
  const resumable = Boolean(overview.active_assessment_id)
  const blocked = !resumable && !overview.can_start
  const checkpoint = overview.checkpoint
  const usage = overview.daily_usage
  const guidance = BLOCKED[overview.blocked_reason]
  const status = resumable ? 'In progress' : blocked ? 'Unavailable' : 'Available'
  return (
    <article className="assessment-card">
      <div className="assessment-card-top">
        <span className="assessment-category">
          <GraduationCap aria-hidden="true" /> Checkpoint assessment
        </span>
        <span
          className={`assessment-status ${blocked ? 'assessment-status--upcoming' : ''}`}
        >
          {status}
        </span>
      </div>
      <h3>{checkpoint?.title || 'Your next assessment'}</h3>
      <p className="assessment-card-description">
        {blocked
          ? blockedText(overview)
          : '10 questions on your active roadmap checkpoint, one at a time, with the correct answer shown after each one.'}
      </p>
      <div className="assessment-card-meta">
        {overview.target_role_label && <span>{overview.target_role_label}</span>}
        {overview.next_difficulty && (
          <span>
            Level {overview.next_difficulty.level} ·{' '}
            {overview.next_difficulty.label}
          </span>
        )}
        <span>10 questions</span>
        {usage && (
          <span>
            <Clock3 aria-hidden="true" /> {usage.tests_remaining} of{' '}
            {usage.daily_limit} left today
          </span>
        )}
      </div>
      {checkpoint?.topics?.length > 0 && (
        <div className="assessment-skills">
          {checkpoint.topics.slice(0, 8).map((topic) => (
            <span key={topic}>{topic}</span>
          ))}
        </div>
      )}
      <p className="assessment-card-reason">
        Difficulty rises by one level with each assessment. Your score updates
        your skill gaps, roadmap progress and career growth.
      </p>
      {resumable ? (
        <button
          type="button"
          className="button button--primary button--small assessment-card-action"
          onClick={onResume}
        >
          Resume Assessment <ArrowRight aria-hidden="true" />
        </button>
      ) : blocked && guidance?.to ? (
        <Link
          className="button button--primary button--small assessment-card-action"
          to={guidance.to}
        >
          {guidance.action} <ArrowRight aria-hidden="true" />
        </Link>
      ) : (
        <button
          type="button"
          className="button button--primary button--small assessment-card-action"
          disabled={blocked || starting}
          onClick={onStart}
        >
          {blocked ? 'Not available now' : 'Take Assessment'}{' '}
          <ArrowRight aria-hidden="true" />
        </button>
      )}
    </article>
  )
}

export function AssessmentHistory({ records, onView, onResume }) {
  return records.length ? (
    <div className="assessment-history-wrap">
      <table className="assessment-history">
        <caption className="sr-only">Your assessment history</caption>
        <thead>
          <tr>
            <th>Assessment</th>
            <th>Level</th>
            <th>Role</th>
            <th>Date</th>
            <th>Score</th>
            <th>Status</th>
            <th>
              <span className="sr-only">Action</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.assessment_id}>
              <td>
                <strong>{record.checkpoint?.title || 'Role assessment'}</strong>
              </td>
              <td>
                {record.difficulty_level} · {record.difficulty_label}
              </td>
              <td>{record.target_role_label}</td>
              <td>{formatDate(record.submitted_at || record.created_at)}</td>
              <td>{formatScore(record.score_percentage)}</td>
              <td>
                <span
                  className={`assessment-status ${
                    record.status === 'completed'
                      ? 'assessment-status--completed'
                      : record.status === 'expired'
                        ? 'assessment-status--upcoming'
                        : ''
                  }`}
                >
                  {STATUS_LABELS[record.status] || record.status}
                </span>
              </td>
              <td>
                {record.status === 'completed' ? (
                  <button
                    type="button"
                    className="icon-action"
                    title="View result"
                    aria-label="View result"
                    onClick={() => onView(record.assessment_id)}
                  >
                    →
                  </button>
                ) : record.status === 'in_progress' ? (
                  <button
                    type="button"
                    className="icon-action"
                    title="Resume assessment"
                    aria-label="Resume assessment"
                    onClick={() => onResume(record.assessment_id)}
                  >
                    →
                  </button>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <div className="assessment-inline-empty">
      <BarChart3 aria-hidden="true" />
      <h3>No assessment history yet</h3>
      <p>Your completed assessments and scores will appear here.</p>
    </div>
  )
}

export function AssessmentInstructions({
  overview,
  onCancel,
  onStart,
  starting,
  error,
}) {
  return (
    <div className="assessment-dialog-backdrop">
      <section
        className="assessment-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="assessment-instructions-title"
      >
        <button
          type="button"
          className="dialog-close"
          aria-label="Close instructions"
          onClick={onCancel}
          disabled={starting}
        >
          <X aria-hidden="true" />
        </button>
        <p className="eyebrow">Before you start</p>
        <h2 id="assessment-instructions-title">
          {overview.checkpoint?.title || 'Checkpoint assessment'}
        </h2>
        <p>Questions cover only your active roadmap checkpoint.</p>
        <div className="instruction-meta">
          <span>
            <strong>10</strong> questions
          </span>
          {overview.next_difficulty && (
            <span>
              <strong>Level {overview.next_difficulty.level}</strong>{' '}
              {overview.next_difficulty.label}
            </span>
          )}
          <span>
            <strong>{overview.daily_usage?.tests_remaining}</strong> left today
          </span>
        </div>
        <ul className="instruction-list">
          <li>Questions appear one at a time.</li>
          <li>
            After you submit an answer it is locked, and the correct answer and
            explanation are shown.
          </li>
          <li>
            Starting uses one of today&apos;s assessments, even if you leave
            before finishing. Unfinished assessments expire after their time
            limit.
          </li>
        </ul>
        {starting && (
          <p role="status" aria-live="polite">
            Preparing your questions. This can take up to a minute.
          </p>
        )}
        {error && <AuthStatusMessage type="error">{error}</AuthStatusMessage>}
        <div className="dialog-actions">
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={onCancel}
            disabled={starting}
          >
            Cancel
          </button>
          <button
            type="button"
            className="button button--primary button--small"
            onClick={onStart}
            disabled={starting}
            aria-busy={starting}
          >
            {starting ? 'Preparing…' : 'Start Assessment'}{' '}
            <ArrowRight aria-hidden="true" />
          </button>
        </div>
      </section>
    </div>
  )
}

export function QuestionPalette({ questions, current }) {
  return (
    <aside className="question-palette" aria-label="Question progress">
      <h3>Questions</h3>
      <div className="palette-grid">
        {questions.map((question, index) => {
          const status =
            index === current
              ? 'current'
              : question.answer
                ? question.answer.is_correct
                  ? 'correct'
                  : 'wrong'
                : 'not-visited'
          return (
            <button
              type="button"
              key={question.question_id}
              className={`palette-button palette-button--${status}`}
              aria-label={`Question ${index + 1}, ${status.replace('-', ' ')}`}
              aria-current={index === current ? 'step' : undefined}
              disabled
            >
              {index + 1}
            </button>
          )
        })}
      </div>
      <div className="palette-legend">
        <span>
          <i className="legend-current" /> Current
        </span>
        <span>
          <i className="legend-correct" /> Correct
        </span>
        <span>
          <i className="legend-wrong" /> Incorrect
        </span>
        <span>
          <i className="legend-unvisited" /> Not answered
        </span>
      </div>
    </aside>
  )
}

export function ExamTimer({ seconds }) {
  const safe = Math.max(seconds, 0)
  const minutes = Math.floor(safe / 60)
    .toString()
    .padStart(2, '0')
  const remainder = (safe % 60).toString().padStart(2, '0')
  return (
    <div
      className="exam-timer"
      aria-label={`Time remaining ${minutes} minutes ${remainder} seconds`}
    >
      <Timer aria-hidden="true" />
      <span>
        {minutes}:{remainder}
      </span>
      <small>time left</small>
    </div>
  )
}

function optionClass(key, selected, answer) {
  if (answer) {
    if (key === answer.correct_answer) return 'answer-option is-correct'
    if (key === answer.selected_answer) return 'answer-option is-wrong'
    return 'answer-option'
  }
  return `answer-option ${selected === key ? 'is-selected' : ''}`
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
  return (
    <section className="exam-shell">
      <div className="exam-header">
        <div>
          <p className="eyebrow">
            Level {assessment.difficulty_level} · {assessment.difficulty_label}
          </p>
          <h2>{assessment.checkpoint?.title || 'Checkpoint assessment'}</h2>
          <p>
            Question {current + 1} of {questions.length}
          </p>
        </div>
        <ExamTimer seconds={seconds} />
      </div>
      <div
        className="exam-progress"
        role="progressbar"
        aria-label="Questions answered"
        aria-valuenow={answeredCount}
        aria-valuemin="0"
        aria-valuemax={questions.length}
      >
        <span style={{ width: `${(answeredCount / questions.length) * 100}%` }} />
      </div>
      <div className="exam-layout">
        <div className="exam-question">
          <div className="exam-question-top">
            <span>
              {question.skill}
              {question.topic ? ` · ${question.topic}` : ''}
            </span>
          </div>
          <h3>{question.question_text}</h3>
          <fieldset disabled={Boolean(answer) || submitting}>
            <legend className="sr-only">Choose one answer</legend>
            {OPTION_KEYS.map((key) => (
              <label className={optionClass(key, selected, answer)} key={key}>
                <input
                  type="radio"
                  name={question.question_id}
                  checked={(answer ? answer.selected_answer : selected) === key}
                  onChange={() => onSelect(key)}
                />
                <span>
                  {key}. {question.options[key]}
                </span>
              </label>
            ))}
          </fieldset>
          {answer && (
            <div
              className={`exam-feedback exam-feedback--${answer.is_correct ? 'correct' : 'wrong'}`}
              role="status"
              aria-live="polite"
            >
              <strong>
                {answer.is_correct ? (
                  <>
                    <Check aria-hidden="true" /> Correct
                  </>
                ) : (
                  <>
                    <X aria-hidden="true" /> Incorrect
                  </>
                )}
              </strong>
              <p>
                Correct answer: {answer.correct_answer}.{' '}
                {question.options[answer.correct_answer]}
              </p>
              <p>{answer.explanation}</p>
            </div>
          )}
          {error && <AuthStatusMessage type="error">{error}</AuthStatusMessage>}
          <div className="exam-actions">
            <button
              type="button"
              className="button button--secondary button--small"
              onClick={onExit}
            >
              Save and exit
            </button>
            <div>
              {!answer ? (
                <button
                  type="button"
                  className="button button--primary button--small"
                  onClick={onSubmitAnswer}
                  disabled={!selected || submitting}
                  aria-busy={submitting}
                >
                  {submitting ? 'Checking…' : 'Submit Answer'}
                </button>
              ) : (
                <button
                  type="button"
                  className="button button--primary button--small"
                  onClick={onNext}
                >
                  {isLast ? 'View Results' : 'Next Question'}{' '}
                  <ArrowRight aria-hidden="true" />
                </button>
              )}
            </div>
          </div>
        </div>
        <QuestionPalette questions={questions} current={current} />
      </div>
    </section>
  )
}

export function ExamLoading({ message }) {
  return (
    <div className="exam-loading" role="status" aria-live="polite">
      <CircleAlert aria-hidden="true" />
      <p>{message}</p>
    </div>
  )
}

export function AssessmentResults({ data, onBack }) {
  const { result, answer_review: review } = data
  const score = Math.round(Number(result.score_percentage))
  const skills = [...new Set(review.map((item) => item.skill))]
  return (
    <section className="assessment-results">
      <div className="results-heading">
        <span className="results-icon">
          <Check aria-hidden="true" />
        </span>
        <div>
          <p className="eyebrow">
            Level {data.difficulty_level} · {data.target_role_label}
          </p>
          <h2>{data.checkpoint?.title || 'Assessment result'}</h2>
          <p>Your result has been saved to your progress.</p>
        </div>
      </div>
      <div className="results-score">
        <strong>{score}%</strong>
        <span>Your score</span>
        <div
          className="portal-progress"
          role="progressbar"
          aria-label="Assessment score"
          aria-valuenow={score}
          aria-valuemin="0"
          aria-valuemax="100"
        >
          <span
            className="portal-progress-fill portal-progress-fill--blue"
            style={{ width: `${score}%` }}
          />
        </div>
      </div>
      <div className="results-summary">
        <span>
          <strong>{result.correct_answers}</strong>Correct answers
        </span>
        <span>
          <strong>{result.incorrect_answers}</strong>Incorrect answers
        </span>
        <span>
          <strong>{result.total_questions}</strong>Total questions
        </span>
        <span>
          <strong>+{Number(result.growth_points_awarded)}</strong>Career growth
          points
        </span>
      </div>
      <div className="results-grid">
        <div>
          <h3>Skill-wise performance</h3>
          {skills.map((skill) => {
            const items = review.filter((item) => item.skill === skill)
            const correct = items.filter((item) => item.is_correct).length
            const percent = Math.round((correct / items.length) * 100)
            return (
              <div className="result-skill" key={skill}>
                <div>
                  <span>{skill}</span>
                  <strong>{percent}%</strong>
                </div>
                <div className="portal-progress">
                  <span
                    className="portal-progress-fill portal-progress-fill--blue"
                    style={{ width: `${percent}%` }}
                  />
                </div>
              </div>
            )
          })}
        </div>
        <div className="results-learning">
          <h3>Suggested learning areas</h3>
          <p>
            Review the concepts connected to questions you missed, then revisit
            targeted resources.
          </p>
          <Link
            className="button button--secondary button--small"
            to="/learning"
          >
            View Learning Resources <ArrowRight aria-hidden="true" />
          </Link>
        </div>
      </div>
      <button
        type="button"
        className="button button--primary button--small"
        onClick={onBack}
      >
        <RotateCcw aria-hidden="true" /> Return to Assessments
      </button>
    </section>
  )
}
