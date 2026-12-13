export const automaticCheckDelays = [0, 2000, 6000, 12000]

export function needsGenerationReconciliation(error) {
  return !error?.status || error.status === 409 || (error.status >= 500 && !error.generationFailed)
}

export async function reconcileAssessment({ delays, wait, isCurrent, readOverview, readAssessment }) {
  let overview
  for (const delay of delays) {
    if (delay) await wait(delay)
    if (!isCurrent()) return null
    overview = await readOverview()
    if (!isCurrent()) return null
    const id = overview.isError ? null : overview.data?.active_assessment_id
    if (!id) continue
    try {
      const assessment = await readAssessment(id)
      if (!isCurrent()) return null
      if (assessment.status === 'in_progress') return { assessment }
    } catch {
      // The assessment can expire or complete between overview and detail.
    }
  }
  return isCurrent() ? { overview } : null
}
