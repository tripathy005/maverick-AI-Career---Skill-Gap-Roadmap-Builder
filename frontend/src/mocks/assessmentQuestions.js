export const demoQuestions = [
  {
    id: 'question-1',
    prompt:
      'Which approach keeps a React list item identity stable when the list changes?',
    skill: 'React',
    options: [
      'A random number on every render',
      'A stable key from the item identity',
      'The array index in every case',
      'The visible label only',
    ],
    answer: 1,
  },
  {
    id: 'question-2',
    prompt:
      'Which HTTP method is normally used to partially update an existing resource?',
    skill: 'REST APIs',
    options: ['GET', 'POST', 'PATCH', 'TRACE'],
    answer: 2,
  },
  {
    id: 'question-3',
    prompt: 'What does a JavaScript Promise represent?',
    skill: 'JavaScript',
    options: [
      'A guaranteed synchronous value',
      'The eventual result of an asynchronous operation',
      'A CSS layout rule',
      'A database table',
    ],
    answer: 1,
  },
  {
    id: 'question-4',
    prompt: 'Which SQL clause filters grouped rows after aggregation?',
    skill: 'SQL',
    options: ['WHERE', 'ORDER BY', 'HAVING', 'LIMIT'],
    answer: 2,
  },
  {
    id: 'question-5',
    prompt:
      'Which response status communicates that authentication is required or invalid?',
    skill: 'REST APIs',
    options: ['200', '201', '401', '304'],
    answer: 2,
  },
]
