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
      const searchable = [resource.title, resource.description, resource.skills.join(' '), resource.provider]
        .join(' ')
        .toLowerCase()
      return (
        (!query || searchable.includes(query)) &&
        (filters.category === 'All Resources' || resource.category === filters.category) &&
        (filters.difficulty === 'All Levels' || resource.difficulty === filters.difficulty) &&
        (filters.skill === 'All Skills' || resource.skills.includes(filters.skill)) &&
        (filters.status === 'All' ||
          (filters.status === 'Saved' ? resource.saved : resource.status === filters.status)) &&
        (filters.cost === 'All' || resource.cost === filters.cost)
      )
    })
    // "Recommended" keeps the backend's ranking order.
    return filters.sort === 'Title A–Z'
      ? [...result].sort((a, b) => a.title.localeCompare(b.title))
      : result
  }, [filters, resources])
  const activeFilterCount = Object.entries(filters).filter(
    ([key, value]) => key !== 'sort' && value !== defaultLearningFilters[key],
  ).length
  function updateFilter(key, value) {
    setFilters((current) => ({ ...current, [key]: value }))
  }
  function applyFilters(selection) {
    setFilters((current) => ({ ...current, ...selection }))
  }
  function clearFilters() {
    setFilters(defaultLearningFilters)
  }
  return { filters, filteredResources, activeFilterCount, updateFilter, applyFilters, clearFilters }
}
