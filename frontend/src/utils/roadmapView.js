// Maps backend roadmap and skill-gap responses onto the shapes the dashboard components render.
// The backend is the source of truth for every percentage and status; nothing is recalculated here.

const STATUS_LABELS = {
  completed: 'Completed',
  active: 'In Progress',
  upcoming: 'Upcoming',
}

function toNumber(value) {
  const number = Number(value)
  return Number.isFinite(number) ? number : 0
}

function roundOne(value) {
  return Math.round(toNumber(value) * 10) / 10
}

export function formatPercent(value) {
  const rounded = Math.round(toNumber(value) * 10) / 10
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1)
}

export function formatDuration(days) {
  const total = toNumber(days)
  if (total >= 7 && total % 7 === 0) {
    const weeks = total / 7
    return `${weeks} week${weeks === 1 ? '' : 's'}`
  }
  return `${total} day${total === 1 ? '' : 's'}`
}

export function toMilestones(roadmap) {
  return (roadmap?.checkpoints || []).map((checkpoint) => ({
    id: checkpoint.checkpoint_id,
    title: checkpoint.title,
    description: checkpoint.description,
    status: STATUS_LABELS[checkpoint.status] || 'Upcoming',
    progress: toNumber(checkpoint.progress_percentage),
    duration: formatDuration(checkpoint.duration_days),
    skills: (checkpoint.related_skills || []).join(', '),
  }))
}

export function roadmapSummary(roadmap) {
  const checkpoints = roadmap?.checkpoints || []
  const active = checkpoints.find((item) => item.status === 'active')
  return {
    completed: checkpoints.filter((item) => item.status === 'completed').length,
    inProgress: active ? 1 : 0,
    total: checkpoints.length,
    overall: toNumber(roadmap?.overall_progress_percentage),
    activeTitle: active?.title || '',
  }
}

function skillTone(gap) {
  if (gap === 0) return 'success'
  return gap <= 20 ? 'warning' : 'error'
}

export function toSkillRows(skills) {
  return (skills || []).map((skill) => {
    const assessed = skill.evidence_status === 'assessed'
    const current = assessed ? roundOne(skill.current_proficiency) : null
    const target = roundOne(skill.target_proficiency)
    const gap = assessed ? roundOne(skill.remaining_gap) : null
    return {
      name: skill.skill,
      current,
      target,
      gap,
      evidence: skill.evidence_status,
      action: skill.recommended_action,
      // Unmeasured skills point to assessments; measured gaps point to learning.
      to: assessed ? '/learning' : '/assessments',
      tone: assessed ? skillTone(gap) : 'warning',
    }
  })
}

const ASSESSMENT_STATUS = {
  completed: 'Completed',
  in_progress: 'In Progress',
  expired: 'Expired',
}

function shortDate(value) {
  return value
    ? new Date(value).toLocaleDateString(undefined, { day: '2-digit', month: 'short' })
    : '—'
}

// history is newest first (from GET /assessments/overview/).
export function completedAssessments(history) {
  return (history || []).filter((item) => item.status === 'completed')
}

// One point per completed assessment, oldest to newest: correct answers out of 10.
// Several tests on the same day get numbered labels ("Dec 13", "Dec 13 (2)").
export function toChartPoints(history, limit = 10) {
  const perDay = {}
  return completedAssessments(history)
    .slice(0, limit)
    .reverse()
    .map((item) => {
      const day = shortDate(item.submitted_at)
      perDay[day] = (perDay[day] || 0) + 1
      return {
        label: perDay[day] > 1 ? `${day} (${perDay[day]})` : day,
        score: toNumber(item.correct_answers),
      }
    })
}

export function toRecentRows(history, limit = 5) {
  return (history || []).slice(0, limit).map((item) => ({
    id: item.assessment_id,
    name: item.checkpoint?.title || 'Role assessment',
    related: item.target_role_label,
    type: `Level ${item.difficulty_level} · ${item.difficulty_label}`,
    date: shortDate(item.submitted_at || item.created_at),
    score:
      item.score_percentage === null || item.score_percentage === undefined
        ? '—'
        : `${formatPercent(item.score_percentage)}%`,
    status: ASSESSMENT_STATUS[item.status] || 'Pending',
  }))
}

export function skillSummary(skills) {
  const rows = skills || []
  return {
    total: rows.length,
    assessed: rows.filter((skill) => skill.evidence_status === 'assessed').length,
    onTarget: rows.filter(
      (skill) => skill.evidence_status === 'assessed' && toNumber(skill.remaining_gap) === 0,
    ).length,
  }
}
