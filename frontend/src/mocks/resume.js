export const resumeStudent = { role: 'Full Stack Developer' }

export const resumeRecord = {
  filename: 'maverick-resume-preview.pdf',
  format: 'PDF',
  size: '842 KB',
  uploaded: '10 Dec 2026',
  analyzed: '10 Dec 2026',
  status: 'Analysis available',
}

export const resumeAnalysis = {
  ats: 82,
  alignment: 75,
  skillsIdentified: 12,
  suggestedSkills: 4,
  role: 'Full Stack Developer',
  quality: [
    ['Formatting and readability', 88],
    ['Relevant keywords', 76],
    ['Section completeness', 84],
    ['Professional summary', 65],
    ['Technical skills', 81],
    ['Project descriptions', 72],
  ],
  sections: [
    {
      name: 'Contact information',
      status: 'Identified',
      feedback: 'Contact details are easy to locate.',
      suggestion: 'Keep the header compact and consistent.',
    },
    {
      name: 'Professional summary',
      status: 'Needs improvement',
      feedback:
        'The summary could connect experience to the target role more directly.',
      suggestion: 'Mention the type of products and APIs you build.',
    },
    {
      name: 'Education',
      status: 'Identified',
      feedback: 'Education details are present.',
      suggestion:
        'Add relevant coursework only when it strengthens the target role.',
    },
    {
      name: 'Technical skills',
      status: 'Identified',
      feedback: 'Core technologies are listed.',
      suggestion: 'Group skills by language, framework, database and tool.',
    },
    {
      name: 'Projects',
      status: 'Needs improvement',
      feedback: 'Projects are present but outcomes are not always clear.',
      suggestion: 'Add measurable outcomes and links only when verified.',
    },
    {
      name: 'Work experience',
      status: 'Not identified',
      feedback: 'No work experience section was identified in this preview.',
      suggestion:
        'This is optional for freshers; use projects and internships where relevant.',
    },
    {
      name: 'Certifications',
      status: 'Analysis unavailable',
      feedback: 'No authoritative certification verification is available.',
      suggestion: 'Add only certifications you can substantiate.',
    },
  ],
  technicalSkills: [
    'JavaScript',
    'React',
    'Python',
    'Django',
    'REST APIs',
    'SQL',
    'Git',
    'HTML',
    'CSS',
  ],
  softSkills: ['Communication', 'Problem solving', 'Team collaboration'],
  suggestedKeywordList: [
    'TypeScript',
    'Testing',
    'Cloud deployment',
    'System design',
  ],
  comparison: [
    ['HTML', 'Mentioned in resume', 'Demonstrated status unavailable'],
    ['CSS', 'Mentioned in resume', 'Demonstrated status unavailable'],
    ['JavaScript', 'Mentioned in resume', 'Demonstrated status unavailable'],
    ['React', 'Mentioned in resume', 'Requires independent verification'],
    ['Git', 'Mentioned in resume', 'Requires independent verification'],
    ['Testing', 'Not identified', 'Not identified is not proof of absence'],
  ],
}
