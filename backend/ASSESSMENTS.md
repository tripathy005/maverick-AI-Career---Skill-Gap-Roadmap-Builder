# AI career growth assessments

The `apps.assessments` app generates role-specific 10-question multiple-choice assessments with OpenRouter, keeps the answer key on the server, scores submissions, and tracks a cumulative career growth score. The OpenRouter client is isolated in `apps/ai_engine/openrouter.py`.

## Workflow

1. The student completes onboarding. The target role comes from `OnboardingProfile.target_job_role`.
2. `POST /api/v1/assessments/generate/` checks the daily limit and takes a per-student generation lease. It then picks the next difficulty level, calls OpenRouter with no database locks held, validates and deduplicates the result, and publishes the assessment in one transaction.
3. The student receives the questions and options only. Correct answers and explanations are never serialized before submission.
4. `POST /api/v1/assessments/{id}/submit/` evaluates the answers on the server. In one transaction it stores answers, the result, growth history and the new growth score.
5. `GET /api/v1/assessments/{id}/result/` returns the score and a full 10-question answer review.

## Data model

| Model | Purpose and integrity |
| --- | --- |
| `Assessment` | UUID, student, target role, status (`in_progress`, `completed`, `expired`), difficulty level and label, `sequence_number` per student and role, previous assessment, difficulty algorithm version, AI model, prompt version, timestamps and expiry. Unique `(student, target_role, sequence_number)`. Difficulty is constrained to 1–10. |
| `AssessmentQuestion` | UUID, number 1–10, skill, type, difficulty, text, options JSON, and the protected `correct_answer` and `explanation`, plus a normalized fingerprint. Unique `(student, target_role, fingerprint)` blocks exact repeats at the database level. |
| `StudentAnswer` | One per question (one-to-one), with the selected option and `is_correct`. |
| `AssessmentResult` | One per assessment: totals, `score_percentage` and `growth_points_awarded` (Decimal). |
| `CareerGrowth` | One per student. `score` is a Decimal from 0 to 100. |
| `GrowthHistory` | One per assessment (one-to-one), so growth can be awarded only once. Stores previous score, points and new score, and a check constraint forbids decreases. |
| `GenerationLease` | Short-lived per-student guard against duplicate or concurrent generate requests. |

Assessment history is never deleted when a new assessment is created.

## Difficulty progression

The backend chooses the level. The client and AI cannot. The first assessment for a student and role is level 1, then `next = min(previous + 1, 10)`. The level stays at 10 once reached. Progression is independent of scores. The level, label, previous assessment and algorithm version (`linear-v1`) are stored. Any AI response whose metadata or per-question difficulty differs from the requested level is rejected.

## Growth score

`growth_points = correct_answers / 5`, at most 2.00 per assessment, and `new_score = min(100, old_score + growth_points)`. Every student starts at 0. Only submitted assessments award points, and expired or abandoned assessments award none. When the cap is reached, the points recorded are the points actually added. The assessment score (percentage), the career growth score and self-reported skill proficiency are separate values.

## Daily limit

Each student can create at most `ASSESSMENT_DAILY_LIMIT` (default 5) assessments per calendar day in `ASSESSMENT_TIMEZONE` (default `Asia/Kolkata`). Usage is counted from stored `Assessment.created_at`, never from a client date. A created assessment uses a slot even if abandoned. Provider failures and rejected AI output use none. The limit is checked before the AI call and again inside the publishing transaction, which locks the student's user row, so concurrent requests cannot exceed it.

Limit response (HTTP 429):

```json
{"success": false, "error_code": "DAILY_ASSESSMENT_LIMIT_REACHED",
 "message": "You have completed your five assessments for today. Continue tomorrow, and use your time to strengthen your skills.",
 "daily_limit": 5, "tests_used": 5, "tests_remaining": 0, "next_available_at": "2026-12-13T00:00:00+05:30"}
```

## Question uniqueness

- **Exact repeats:** a SHA-256 of the normalized question text (NFKC, case-folded, punctuation removed, whitespace collapsed). It is checked against all of the student's earlier questions for the role and enforced by a unique constraint.
- **Close paraphrases:** a Jaccard similarity of content words, with a threshold of 0.8, against the 300 most recent questions and within the new assessment. This is a lexical safeguard, not a guarantee of semantic uniqueness.
- **Prompt context:** the 40 most recent question texts (truncated) are sent to the model as exclusions. Repeated candidates are fed back on the next attempt.
- **Retries:** at most `ASSESSMENT_MAX_GENERATION_ATTEMPTS` (default 3) AI calls, all within `ASSESSMENT_GENERATION_TIMEOUT_SECONDS`. If no valid, unique set is produced, the API returns `AI_GENERATION_FAILED` (503) and publishes nothing.

## OpenRouter integration

- **Configuration:** `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL` (HTTPS only) and `OPENROUTER_MODEL` come from the server environment. The key is excluded from `repr`, logs and error messages.
- **Request handling:** each request is timeout-bounded and gets at most 2 retries with exponential backoff, honouring `Retry-After` up to 10 s, for 408, 429 and 5xx responses and network errors. Errors 401 and 403 are not retried. HTTP redirects are refused and responses are capped at 2 MB.
- **Output format:** the request sends a strict JSON-schema `response_format`. A JSON object wrapped in a Markdown fence is unwrapped, but the content is still fully validated.
- **Validation:** `validation.py` requires exactly 10 questions numbered 1–10, options A–D that are distinct and non-empty, one correct key among A–D, the requested difficulty, known question types, length limits, no control characters, and no unexpected fields.
- **Prompt:** the system prompt lives in `prompts.py` with version `assessment-v1`. Student data goes in a separate user message as a JSON object, and the model is told to treat it as data only.
- **Data minimization:** the prompt includes role, domain, qualification and specialization, experience, objective, skills with self-reported proficiency, tools, self-declared certifications, previous scores, weak skills and recent question texts. It excludes name, email, college and project descriptions. Prompts and answer keys are never logged.

Question skills use the learning-resource vocabulary. The prompt (version `assessment-v2`) lists `allowed_skills`, which are the student's canonical skills plus their role and domain skills, and `supporting_skills`, such as Problem Solving. The validator maps names like "Python Fundamentals" to `Python` and rejects unknown skills. Submitted answers feed the per-skill learning stages described in [LEARNING_RESOURCES.md](LEARNING_RESOURCES.md).

The profile has no separate soft-skills or "currently learning" field. Beginner-level skill entries are sent as `skills_currently_learning`.

## API

All endpoints require `Authorization: Bearer <access>`. Every query is scoped to the authenticated student, and other students' IDs return 404. Unknown request fields are rejected, including `score`, `student_id`, `difficulty_level` and `is_correct`.

| Method and path | Description |
| --- | --- |
| `POST /api/v1/assessments/generate/` | Body `{}` or `{"target_role": "Backend Developer"}`, which must match the profile's role. 201 with the assessment and `daily_usage`. |
| `GET /api/v1/assessments/{id}/` | Questions and options only. Overdue assessments are marked `expired`. |
| `POST /api/v1/assessments/{id}/submit/` | `{"answers": [{"question_id": "...", "selected_answer": "A"}, ...]}` with exactly 10 unique answers belonging to this assessment. 200 with result and review. |
| `GET /api/v1/assessments/{id}/result/` | Result and 10-item answer review. 409 `NOT_SUBMITTED` before submission. |
| `GET /api/v1/assessments/history/` | Paginated (`page`, `page_size` ≤ 50), newest first, with no answer keys. |
| `GET /api/v1/assessments/growth/` | `career_growth_score`, `previous_score`, `total_growth_points_earned`, `assessment_count`, `by_role` and `recent_history`. |
| `GET /api/v1/assessments/daily-usage/` | `{daily_limit, tests_used, tests_remaining, reset_at}`. |

Pre-submission question shape:

```json
{"question_id": "uuid", "question_number": 1, "skill": "Python Fundamentals",
 "question_text": "...", "options": {"A": "...", "B": "...", "C": "...", "D": "..."}}
```

Submission result:

```json
{"success": true, "assessment_id": "uuid", "status": "completed",
 "result": {"total_questions": 10, "correct_answers": 7, "incorrect_answers": 3, "score_percentage": 70.0, "growth_points_awarded": 1.4},
 "answer_review": [{"question_id": "uuid", "question_number": 1, "skill": "...", "question_text": "...", "options": {...},
                    "selected_answer": "B", "correct_answer": "A", "is_correct": false, "explanation": "..."}]}
```

Error codes:

| Code | Status | Meaning |
| --- | --- | --- |
| `ONBOARDING_REQUIRED` | 400 | The student hasn't completed onboarding. |
| `TARGET_ROLE_MISMATCH` | 400 | `target_role` doesn't match the profile's role. |
| `DAILY_ASSESSMENT_LIMIT_REACHED` | 429 | The daily limit is used up. |
| `GENERATION_IN_PROGRESS` | 409 | Another generate request for this student is still running. |
| `GENERATION_CONFLICT` | 409 | A concurrent change was detected while publishing. Retry. |
| `AI_UNAVAILABLE` | 503 | The AI provider is not configured or not reachable. |
| `AI_RATE_LIMITED` | 503 | The AI provider is rate-limiting requests. |
| `AI_GENERATION_FAILED` | 503 | No valid, unique set of questions was produced. |
| `INVALID_ANSWERS` | 400 | The submitted answers are incomplete, duplicated or belong to another assessment. |
| `ALREADY_SUBMITTED` | 409 | The assessment was already submitted. |
| `ASSESSMENT_EXPIRED` | 409 | The assessment expired before submission. |
| `NOT_SUBMITTED` | 409 | Results were requested before submission. |
| `NOT_FOUND` | 404 | The assessment doesn't exist or belongs to another student. |

Rate limits, in addition to the daily cap: generation is limited to 10 requests per hour and submission to 60 per hour per user.

## Configuration

| Variable | Default |
| --- | --- |
| `OPENROUTER_API_KEY` | Required |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` |
| `OPENROUTER_MODEL` | `meta/muse-ember-1.1:free` |
| `OPENROUTER_TIMEOUT_SECONDS` | 60, per HTTP attempt |
| `OPENROUTER_MAX_RETRIES` | 2 |
| `OPENROUTER_MAX_OUTPUT_TOKENS` | 6000 |
| `ASSESSMENT_TIMEZONE` | `Asia/Kolkata` |
| `ASSESSMENT_DAILY_LIMIT` | 5 |
| `ASSESSMENT_EXPIRY_MINUTES` | 60 |
| `ASSESSMENT_GENERATION_TIMEOUT_SECONDS` | 90, the total budget for all AI attempts |
| `ASSESSMENT_MAX_GENERATION_ATTEMPTS` | 3 |

Generation runs inside the request, because no background worker is approved. `backend/gunicorn.conf.py` raises gunicorn's worker timeout to 120 seconds, above the generation budget. See [DEPLOYMENT.md](DEPLOYMENT.md).

## Local setup and tests

```powershell
Set-Location backend
.\.venv\Scripts\python.exe manage.py migrate assessments --settings=config.settings.development
.\.venv\Scripts\python.exe manage.py test apps.assessments --keepdb --noinput --settings=config.settings.development
```

The test suite mocks OpenRouter and never contacts the provider. Confirm that `DATABASE_URL` points at a development database before migrating.
