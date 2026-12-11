import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
  Check,
  CircleAlert,
  Clock3,
  Filter,
  Flag,
  GraduationCap,
  RotateCcw,
  Search,
  Timer,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'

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

export function AssessmentFilters({
  filters,
  category,
  activeFilterCount,
  resultCount,
  onUpdate,
  onCategory,
  onClear,
}) {
  const categories = [
    'All Assessments',
    'Initial Assessment',
    'Weekly Reassessment',
    'Mock Tests',
    'Assignments',
    'Assessment History',
  ]
  return (
    <div className="assessment-filter-panel">
      <div
        className="assessment-tabs"
        role="tablist"
        aria-label="Assessment categories"
      >
        {categories.map((item) => (
          <button
            key={item}
            type="button"
            role="tab"
            aria-selected={category === item}
            className={category === item ? 'is-active' : ''}
            onClick={() => onCategory(item)}
          >
            {item}
          </button>
        ))}
      </div>
      <div className="assessment-filter-controls">
        <div className="assessment-search">
          <Search aria-hidden="true" />
          <label className="sr-only" htmlFor="assessment-search">
            Search assessments
          </label>
          <input
            id="assessment-search"
            value={filters.query}
            onChange={(event) => onUpdate('query', event.target.value)}
            placeholder="Search by title, role or skill"
          />
        </div>
        <label className="assessment-select">
          <span>Career role</span>
          <select
            value={filters.role}
            onChange={(event) => onUpdate('role', event.target.value)}
          >
            <option>All Roles</option>
            <option>Frontend Developer</option>
            <option>Backend Developer</option>
            <option>Full Stack Developer</option>
            <option>Data Analyst</option>
          </select>
        </label>
        <label className="assessment-select">
          <span>Difficulty</span>
          <select
            value={filters.difficulty}
            onChange={(event) => onUpdate('difficulty', event.target.value)}
          >
            <option>All Levels</option>
            <option>Beginner</option>
            <option>Intermediate</option>
            <option>Advanced</option>
          </select>
        </label>
        <label className="assessment-select">
          <span>Status</span>
          <select
            value={filters.status}
            onChange={(event) => onUpdate('status', event.target.value)}
          >
            <option>All Statuses</option>
            <option>Available</option>
            <option>Upcoming</option>
            <option>Completed</option>
          </select>
        </label>
        {(activeFilterCount > 0 || category !== 'All Assessments') && (
          <button type="button" className="clear-filters" onClick={onClear}>
            <X aria-hidden="true" /> Clear filters
          </button>
        )}
      </div>
      <p className="assessment-result-count">
        <Filter aria-hidden="true" /> {resultCount} development record
        {resultCount === 1 ? '' : 's'}
      </p>
    </div>
  )
}

export function AssessmentCard({ assessment, onStart }) {
  const isAssignment = assessment.category === 'Assignments'
  return (
    <article className="assessment-card">
      <div className="assessment-card-top">
        <span className="assessment-category">
          <GraduationCap aria-hidden="true" /> {assessment.category}
        </span>
        <span
          className={`assessment-status assessment-status--${assessment.status.toLowerCase()}`}
        >
          {assessment.status}
        </span>
      </div>
      <h3>{assessment.title}</h3>
      <p className="assessment-card-description">{assessment.description}</p>
      <div className="assessment-card-meta">
        <span>{assessment.role}</span>
        <span>{assessment.difficulty}</span>
        <span>
          <Clock3 aria-hidden="true" /> {assessment.duration}
        </span>
        {!isAssignment && <span>{assessment.questions} questions</span>}
      </div>
      <div className="assessment-skills">
        {assessment.skills.map((skill) => (
          <span key={skill}>{skill}</span>
        ))}
      </div>
      <p className="assessment-card-reason">{assessment.reason}</p>
      <button
        type="button"
        className="button button--primary button--small assessment-card-action"
        disabled={
          assessment.status === 'Upcoming' || assessment.status === 'Completed'
        }
        onClick={() => onStart(assessment)}
      >
        {isAssignment
          ? 'View Assignment'
          : assessment.status === 'Completed'
            ? 'Completed'
            : assessment.status === 'Upcoming'
              ? 'Not available yet'
              : 'Start Assessment'}{' '}
        <ArrowRight aria-hidden="true" />
      </button>
    </article>
  )
}

export function AssessmentHistory({ records }) {
  return records.length ? (
    <div className="assessment-history-wrap">
      <table className="assessment-history">
        <caption className="sr-only">Illustrative assessment history</caption>
        <thead>
          <tr>
            <th>Assessment</th>
            <th>Category</th>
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
            <tr key={record.id}>
              <td>
                <strong>{record.title}</strong>
              </td>
              <td>{record.category}</td>
              <td>{record.role}</td>
              <td>{record.date}</td>
              <td>{record.score}</td>
              <td>
                <span className="assessment-status assessment-status--completed">
                  {record.status}
                </span>
              </td>
              <td>
                <button
                  type="button"
                  className="icon-action"
                  disabled
                  title="Results are illustrative only"
                >
                  →
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <div className="assessment-inline-empty">
      <BarChart3 aria-hidden="true" />
      <h3>No assessment history available</h3>
      <p>
        Authoritative assessment history will appear after backend integration.
      </p>
    </div>
  )
}

export function AssessmentInstructions({ assessment, onCancel, onStart }) {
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
        >
          <X aria-hidden="true" />
        </button>
        <p className="eyebrow">Development preview</p>
        <h2 id="assessment-instructions-title">{assessment.title}</h2>
        <p>{assessment.description}</p>
        <div className="instruction-meta">
          <span>
            <strong>{assessment.questions || 'Practical task'}</strong>
            {assessment.questions ? ' questions' : ' assignment'}
          </span>
          <span>
            <strong>{assessment.duration}</strong> estimated
          </span>
          <span>
            <strong>{assessment.difficulty}</strong> level
          </span>
        </div>
        <ul className="instruction-list">
          <li>Read each question carefully and choose the best answer.</li>
          <li>You can move between questions and mark one for review.</li>
          <li>This preview does not save an attempt or update your account.</li>
        </ul>
        <div className="dialog-actions">
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            className="button button--primary button--small"
            onClick={onStart}
          >
            Start Demo Assessment <ArrowRight aria-hidden="true" />
          </button>
        </div>
      </section>
    </div>
  )
}

export function QuestionPalette({
  questions,
  current,
  answers,
  visited,
  marked,
  onSelect,
}) {
  return (
    <aside className="question-palette" aria-label="Question navigation">
      <h3>Questions</h3>
      <div className="palette-grid">
        {questions.map((question, index) => {
          const status =
            index === current
              ? 'current'
              : marked.has(question.id)
                ? 'marked'
                : answers[question.id] !== undefined
                  ? 'answered'
                  : visited.has(question.id)
                    ? 'unanswered'
                    : 'not-visited'
          return (
            <button
              type="button"
              key={question.id}
              className={`palette-button palette-button--${status}`}
              aria-label={`Question ${index + 1}, ${status.replace('-', ' ')}`}
              aria-current={index === current ? 'step' : undefined}
              onClick={() => onSelect(index)}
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
          <i className="legend-answered" /> Answered
        </span>
        <span>
          <i className="legend-marked" /> Review
        </span>
        <span>
          <i className="legend-unvisited" /> Not visited
        </span>
      </div>
    </aside>
  )
}

export function ExamTimer({ seconds }) {
  const minutes = Math.floor(seconds / 60)
    .toString()
    .padStart(2, '0')
  const remainder = (seconds % 60).toString().padStart(2, '0')
  return (
    <div
      className="exam-timer"
      aria-label={`Illustrative time remaining ${minutes} minutes ${remainder} seconds`}
    >
      <Timer aria-hidden="true" />
      <span>
        {minutes}:{remainder}
      </span>
      <small>demo timer</small>
    </div>
  )
}

export function ExamInterface({
  assessment,
  questions,
  current,
  answers,
  marked,
  onAnswer,
  onNavigate,
  onToggleMarked,
  onClear,
  onSubmit,
  seconds,
  loading,
}) {
  if (loading)
    return (
      <div className="exam-loading" role="status" aria-live="polite">
        <CircleAlert aria-hidden="true" />
        <p>Loading demo questions…</p>
      </div>
    )
  const question = questions[current]
  return (
    <section className="exam-shell">
      <div className="exam-header">
        <div>
          <p className="eyebrow">Development examination preview</p>
          <h2>{assessment.title}</h2>
          <p>
            Question {current + 1} of {questions.length}
          </p>
        </div>
        <ExamTimer seconds={seconds} />
      </div>
      <div className="exam-progress" aria-label="Question progress">
        <span
          style={{ width: `${((current + 1) / questions.length) * 100}%` }}
        />
      </div>
      <div className="exam-layout">
        <div className="exam-question">
          <div className="exam-question-top">
            <span>{question.skill}</span>
            <button
              type="button"
              className={`mark-question ${marked.has(question.id) ? 'is-marked' : ''}`}
              aria-pressed={marked.has(question.id)}
              onClick={() => onToggleMarked(question.id)}
            >
              <Flag aria-hidden="true" />{' '}
              {marked.has(question.id)
                ? 'Marked for review'
                : 'Mark for review'}
            </button>
          </div>
          <h3>{question.prompt}</h3>
          <fieldset>
            <legend className="sr-only">Choose one answer</legend>
            {question.options.map((option, index) => (
              <label
                className={`answer-option ${answers[question.id] === index ? 'is-selected' : ''}`}
                key={option}
              >
                <input
                  type="radio"
                  name={question.id}
                  checked={answers[question.id] === index}
                  onChange={() => onAnswer(question.id, index)}
                />
                <span>{option}</span>
              </label>
            ))}
          </fieldset>
          <div className="exam-actions">
            <button
              type="button"
              className="button button--secondary button--small"
              onClick={onClear}
              disabled={answers[question.id] === undefined}
            >
              Clear response
            </button>
            <div>
              <button
                type="button"
                className="button button--secondary button--small"
                onClick={() => onNavigate(current - 1)}
                disabled={current === 0}
              >
                <ArrowLeft aria-hidden="true" /> Previous
              </button>
              {current < questions.length - 1 ? (
                <button
                  type="button"
                  className="button button--primary button--small"
                  onClick={() => onNavigate(current + 1)}
                >
                  Next <ArrowRight aria-hidden="true" />
                </button>
              ) : (
                <button
                  type="button"
                  className="button button--primary button--small"
                  onClick={onSubmit}
                >
                  Submit Demo Assessment
                </button>
              )}
            </div>
          </div>
        </div>
        <QuestionPalette
          questions={questions}
          current={current}
          answers={answers}
          visited={
            new Set(questions.slice(0, current + 1).map((item) => item.id))
          }
          marked={marked}
          onSelect={onNavigate}
        />
      </div>
    </section>
  )
}

export function SubmissionDialog({
  questions,
  answers,
  marked,
  onCancel,
  onConfirm,
}) {
  const unanswered = questions.length - Object.keys(answers).length
  return (
    <div className="assessment-dialog-backdrop">
      <section
        className="assessment-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="submission-title"
      >
        <p className="eyebrow">Confirm demo submission</p>
        <h2 id="submission-title">Ready to finish?</h2>
        <p>
          This result is illustrative and will not be saved to your student
          account.
        </p>
        <div className="submission-summary">
          <span>
            <strong>{questions.length}</strong>Total questions
          </span>
          <span>
            <strong>{Object.keys(answers).length}</strong>Answered
          </span>
          <span>
            <strong>{unanswered}</strong>Unanswered
          </span>
          <span>
            <strong>{marked.size}</strong>Marked for review
          </span>
        </div>
        <div className="dialog-actions">
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={onCancel}
          >
            Continue Assessment
          </button>
          <button
            type="button"
            className="button button--primary button--small"
            onClick={onConfirm}
          >
            Confirm Demo Submission <Check aria-hidden="true" />
          </button>
        </div>
      </section>
    </div>
  )
}

export function AssessmentResults({
  assessment,
  questions,
  answers,
  seconds,
  onBack,
}) {
  const correct = questions.filter(
    (question) => answers[question.id] === question.answer,
  ).length
  const answered = Object.keys(answers).length
  const score = Math.round((correct / questions.length) * 100)
  return (
    <section className="assessment-results">
      <div className="results-heading">
        <span className="results-icon">
          <Check aria-hidden="true" />
        </span>
        <div>
          <p className="eyebrow">Illustrative result preview</p>
          <h2>{assessment.title}</h2>
          <p>This result is not authoritative and has not been saved.</p>
        </div>
      </div>
      <div className="results-score">
        <strong>{score}%</strong>
        <span>Demo score</span>
        <div
          className="portal-progress"
          role="progressbar"
          aria-label="Illustrative demo score"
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
          <strong>{correct}</strong>Correct answers
        </span>
        <span>
          <strong>{answered - correct}</strong>Incorrect answers
        </span>
        <span>
          <strong>{questions.length - answered}</strong>Unanswered
        </span>
        <span>
          <strong>{Math.max(0, 15 * 60 - seconds)}s</strong>Time used
        </span>
      </div>
      <div className="results-grid">
        <div>
          <h3>Skill-wise performance</h3>
          {[...new Set(questions.map((question) => question.skill))].map(
            (skill) => {
              const skillQuestions = questions.filter(
                (question) => question.skill === skill,
              )
              const skillCorrect = skillQuestions.filter(
                (question) => answers[question.id] === question.answer,
              ).length
              return (
                <div className="result-skill" key={skill}>
                  <div>
                    <span>{skill}</span>
                    <strong>
                      {Math.round((skillCorrect / skillQuestions.length) * 100)}
                      %
                    </strong>
                  </div>
                  <div className="portal-progress">
                    <span
                      className="portal-progress-fill portal-progress-fill--blue"
                      style={{
                        width: `${(skillCorrect / skillQuestions.length) * 100}%`,
                      }}
                    />
                  </div>
                </div>
              )
            },
          )}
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

export function AssessmentNoResults({ onClear }) {
  return (
    <div className="assessment-inline-empty">
      <Search aria-hidden="true" />
      <h3>No matching assessments</h3>
      <p>Try a broader search or clear one or more filters.</p>
      <button
        type="button"
        className="button button--secondary button--small"
        onClick={onClear}
      >
        Clear filters
      </button>
    </div>
  )
}
