import { SectionCard } from '../portal/DashboardComponents.jsx'

function text(value) {
  return typeof value === 'string' && value.trim() ? value : null
}

function entries(value) {
  if (Array.isArray(value))
    return value.map((item, index) => [String(index), item])
  if (value && typeof value === 'object') return Object.entries(value)
  return []
}

function label(value) {
  return value
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function Detail({ value }) {
  if (typeof value === 'string' || typeof value === 'number')
    return <span>{value}</span>
  if (Array.isArray(value))
    return (
      <ul>
        {value.map((item, index) => (
          <li key={index}>
            <Detail value={item} />
          </li>
        ))}
      </ul>
    )
  if (value && typeof value === 'object')
    return (
      <dl>
        {Object.entries(value)
          .filter(([, item]) => item != null && item !== '')
          .map(([key, item]) => (
            <div key={key}>
              <dt>{label(key)}</dt>
              <dd>
                <Detail value={item} />
              </dd>
            </div>
          ))}
      </dl>
    )
  return null
}

function Issue({ issue }) {
  if (!issue || typeof issue !== 'object' || Array.isArray(issue))
    return <Detail value={issue} />

  const { title, severity, detail, fix, ...other } = issue
  return (
    <>
      <div className="ats-issue-head">
        <h4>{text(title) || 'Improvement'}</h4>
        {text(severity) && <span className="ats-severity">{severity}</span>}
      </div>
      {text(detail) && <p>{detail}</p>}
      {text(fix) && (
        <p className="ats-fix">
          <strong>Next step</strong>
          {fix}
        </p>
      )}
      {Object.keys(other).length > 0 && <Detail value={other} />}
    </>
  )
}
export function ResumeResults({ result, file }) {
  const { scored, parsed, warnings } = result
  const meta = parsed?.meta || {}
  const cv = parsed?.cv || {}
  const categories = entries(scored?.categories)
  const issues = Array.isArray(scored?.issues) ? scored.issues : []
  const score = scored?.score
  return (
    <div className="ats-results" aria-live="polite">
      {warnings.map((warning) => (
        <p className="ats-alert" role="status" key={warning}>
          {warning}
        </p>
      ))}
      {scored && (
        <SectionCard
          title="ATS readiness"
          eyebrow="Estimated score"
          className="ats-card--score"
        >
          <div className="ats-score-row">
            <div
              className="ats-score"
              aria-label={`Estimated ATS score ${score} out of 100`}
            >
              <span>
                {score}
                <small>/ 100</small>
              </span>
            </div>
            <div>
              <h4>{text(scored.grade) && `Grade ${scored.grade}`}</h4>
              {text(scored.summary) && <p>{scored.summary}</p>}
              <p>
                ATS readiness is an estimate, not a score from an employer’s
                recruitment system or a hiring guarantee.
              </p>
            </div>
          </div>
        </SectionCard>
      )}
      <SectionCard title="Resume details" className="ats-card--meta">
        <dl className="ats-stat-list">
          <div>
            <dt>File</dt>
            <dd>{file.name}</dd>
          </div>
          <div>
            <dt>Format</dt>
            <dd>{file.name.split('.').pop()?.toUpperCase()}</dd>
          </div>
          {Number.isFinite(meta.words ?? scored?.word_count) && (
            <div>
              <dt>Words</dt>
              <dd>{meta.words ?? scored.word_count}</dd>
            </div>
          )}
          {Number.isFinite(meta.pages) && (
            <div>
              <dt>Pages</dt>
              <dd>{meta.pages}</dd>
            </div>
          )}
          {Array.isArray(meta.sections_found) &&
            meta.sections_found.length > 0 && (
              <div>
                <dt>Detected sections</dt>
                <dd>{meta.sections_found.join(', ')}</dd>
              </div>
            )}
        </dl>
      </SectionCard>
      {categories.length > 0 && (
        <SectionCard title="Category scores" className="ats-card--categories">
          <div className="ats-category-list">
            {categories.map(([key, value]) => {
              const name = text(value?.name) || text(value?.label) || label(key)
              const points = typeof value === 'number' ? value : value?.score
              const valid = Number.isFinite(points) && points >= 0
              const maximum = value?.max
              const hasRange =
                valid &&
                Number.isFinite(maximum) &&
                maximum > 0 &&
                points <= maximum
              return (
                <div className="ats-category" key={key}>
                  <div>
                    <strong>{name}</strong>
                    {valid && (
                      <span>{hasRange ? `${points}/${maximum}` : points}</span>
                    )}
                  </div>
                  {hasRange && (
                    <progress
                      max={maximum}
                      value={points}
                      aria-label={`${name} score`}
                    />
                  )}
                  {text(value?.feedback) && <p>{value.feedback}</p>}
                </div>
              )
            })}
          </div>
        </SectionCard>
      )}
      {issues.length > 0 && (
        <SectionCard
          title="Issues and improvements"
          className="ats-card--issues"
        >
          <ul className="ats-issues">
            {issues.map((issue, index) => (
              <li key={index}>
                <Issue issue={issue} />
              </li>
            ))}
          </ul>
        </SectionCard>
      )}
      {parsed && (
        <SectionCard
          title="Extracted resume information"
          className="ats-card--extracted"
        >
          <details className="ats-extracted">
            <summary>Review extracted fields</summary>
            <div className="ats-detail-grid">
              {Object.entries(cv)
                .filter(
                  ([, value]) =>
                    value != null &&
                    value !== '' &&
                    (!Array.isArray(value) || value.length > 0),
                )
                .map(([key, value]) => (
                  <section key={key}>
                    <h4>{label(key)}</h4>
                    <Detail value={value} />
                  </section>
                ))}
            </div>
          </details>
          {Array.isArray(parsed.warnings) && parsed.warnings.length > 0 && (
            <p className="ats-alert">
              Some information could not be extracted reliably.
            </p>
          )}
        </SectionCard>
      )}
    </div>
  )
}
