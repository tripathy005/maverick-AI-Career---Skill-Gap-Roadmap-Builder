import { useMemo, useState } from 'react'

export const assessmentFilterDefaults = {
  query: '',
  role: 'All Roles',
  difficulty: 'All Levels',
  status: 'All Statuses',
}

export function useAssessmentFilters(records) {
  const [filters, setFilters] = useState(assessmentFilterDefaults)
  const [category, setCategory] = useState('All Assessments')
  const filteredRecords = useMemo(() => {
    const query = filters.query.trim().toLowerCase()
    return records.filter((record) => {
      const searchable = [
        record.title,
        record.description,
        record.role,
        ...record.skills,
      ]
        .join(' ')
        .toLowerCase()
      return (
        (!query || searchable.includes(query)) &&
        (category === 'All Assessments' || record.category === category) &&
        (filters.role === 'All Roles' || record.role === filters.role) &&
        (filters.difficulty === 'All Levels' ||
          record.difficulty === filters.difficulty) &&
        (filters.status === 'All Statuses' || record.status === filters.status)
      )
    })
  }, [category, filters, records])

  function updateFilter(key, value) {
    setFilters((current) => ({ ...current, [key]: value }))
  }

  function clearFilters() {
    setFilters(assessmentFilterDefaults)
    setCategory('All Assessments')
  }

  const activeFilterCount =
    Object.values(filters).filter(Boolean).length -
    4 +
    (category !== 'All Assessments' ? 1 : 0)
  return {
    filters,
    category,
    filteredRecords,
    activeFilterCount,
    updateFilter,
    setCategory,
    clearFilters,
  }
}
