import { useMemo, useState } from 'react'

export const jobFilterDefaults = {
  query: '',
  type: 'All Types',
  arrangement: 'All Arrangements',
  experience: 'All Experience',
  domain: 'All Domains',
  location: 'All Locations',
  sort: 'Recommended',
}

function postingTime(job) {
  return Date.parse(job.posted_at || job.first_collected_at || job.last_collected_at) || 0
}

export function useJobFilters(records, savedRecords) {
  const [filters, setFilters] = useState(jobFilterDefaults)
  const [category, setCategory] = useState('All Opportunities')
  const filteredJobs = useMemo(
    () =>
      (category === 'Saved Opportunities' ? savedRecords : records)
        .filter((job) => {
          const query = filters.query.trim().toLowerCase()
          const searchable = [
            job.title,
            job.company,
            job.location,
            job.domain,
            ...job.skills,
          ]
            .join(' ')
            .toLowerCase()
          return (
            (!query || searchable.includes(query)) &&
            (category === 'All Opportunities' ||
              category === 'Saved Opportunities' ||
              (category === 'Recommended for You'
                ? job.match !== null
                : category === 'Full-time Jobs'
                  ? job.type === 'Full-time'
                  : category === 'Internships'
                    ? job.type === 'Internship'
                    : job.type === 'Part-time')) &&
            (filters.type === 'All Types' || job.type === filters.type) &&
            (filters.arrangement === 'All Arrangements' ||
              job.arrangement === filters.arrangement) &&
            (filters.experience === 'All Experience' ||
              job.experience === filters.experience) &&
            (filters.domain === 'All Domains' ||
              job.domain === filters.domain) &&
            (filters.location === 'All Locations' ||
              job.location === filters.location)
          )
        })
        .sort((a, b) =>
          filters.sort === 'Job Title A–Z'
            ? a.title.localeCompare(b.title)
            : filters.sort === 'Highest Skill Match'
              ? (b.match ?? -1) - (a.match ?? -1)
              : filters.sort === 'Most Recent'
                ? postingTime(b) - postingTime(a)
                : 0,
        ),
    [category, filters, records, savedRecords],
  )
  function updateFilter(key, value) {
    setFilters((current) => ({ ...current, [key]: value }))
  }
  function applyFilters(selection) {
    setFilters((current) => ({ ...current, ...selection }))
  }
  function clearFilters() {
    setFilters(jobFilterDefaults)
  }
  return {
    filters,
    category,
    filteredJobs,
    updateFilter,
    applyFilters,
    setCategory,
    clearFilters,
  }
}
