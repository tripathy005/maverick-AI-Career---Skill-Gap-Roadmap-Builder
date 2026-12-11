import { useMemo, useState } from 'react'

export const defaultLearningFilters = {
  query: '',
  category: 'All Resources',
  difficulty: 'All Levels',
  skill: 'All Skills',
  status: 'All',
  cost: 'All',
  sort: 'Recommended',
}

export function useLearningFilters(resources) {
  const [filters, setFilters] = useState(defaultLearningFilters)
  const filteredResources = useMemo(() => {
    const query = filters.query.trim().toLowerCase()
    const result = resources.filter((resource) => {
      const searchable = [
        resource.title,
        resource.description,
        resource.skill,
        resource.provider,
      ]
        .join(' ')
        .toLowerCase()
      return (
        (!query || searchable.includes(query)) &&
        (filters.category === 'All Resources' ||
          resource.category === filters.category) &&
        (filters.difficulty === 'All Levels' ||
          resource.difficulty === filters.difficulty) &&
        (filters.skill === 'All Skills' || resource.skill === filters.skill) &&
        (filters.status === 'All' ||
          (filters.status === 'Saved'
            ? resource.saved
            : resource.status === filters.status)) &&
        (filters.cost === 'All' || resource.cost === filters.cost)
      )
    })
    return result.sort((a, b) =>
      filters.sort === 'Shortest duration'
        ? a.durationMinutes - b.durationMinutes
        : filters.sort === 'Longest duration'
          ? b.durationMinutes - a.durationMinutes
          : filters.sort === 'Title A–Z'
            ? a.title.localeCompare(b.title)
            : 0,
    )
  }, [filters, resources])
  const activeFilterCount = Object.entries(filters).filter(
    ([key, value]) => key !== 'sort' && value !== defaultLearningFilters[key],
  ).length
  function updateFilter(key, value) {
    setFilters((current) => ({ ...current, [key]: value }))
  }
  function clearFilters() {
    setFilters(defaultLearningFilters)
  }
  return {
    filters,
    filteredResources,
    activeFilterCount,
    updateFilter,
    clearFilters,
  }
}
