# AI career growth assessments

The `apps.assessments` app generates 10-question multiple-choice assessments for the active roadmap checkpoint, keeps the answer key on the server, scores submissions, and tracks a cumulative career growth score. The backend provider selector also serves roadmap generation and the Learning Hub topic planner.

## Workflow

1. The student completes onboarding. The target role comes from `OnboardingProfile.target_job_role`.
2. The student creates a career roadmap (see [ROADMAPS.md](ROADMAPS.md)). Without one, generation returns `409 ROADMAP_REQUIRED`.
3. `POST /api/v1/assessments/generate/` finds the student's active checkpoint, acquires a per-student generation lease and checks the daily limit. It then picks the next difficulty, calls the configured AI provider with no row lock held across the request, validates the checkpoint scope and question uniqueness, and publishes the assessment in one transaction.
4. The student receives the questions and options only. The frontend shows them one at a time. Each answer is sent to `POST /api/v1/assessments/{id}/answer/`, which locks it and reveals that question's correct answer and explanation. Unanswered questions never expose their answer key.
5. The 10th answer (or `POST /api/v1/assessments/{id}/submit/` with all 10 answers at once) evaluates the answers on the server. In one transaction it stores answers, the result, growth history and the new growth score, and updates checkpoint progress.
6. `GET /api/v1/assessments/{id}/result/` returns the score and a full 10-question answer review.

## Data model

| Model | Purpose and integrity |
| --- | --- |
| `Assessment` | UUID, student, target role, roadmap `checkpoint`, status (`in_progress`, `completed`, `expired`), difficulty level and label, `sequence_number` per student and role, previous assessment, difficulty algorithm version, AI model, prompt version, timestamps and expiry. Unique `(student, target_role, sequence_number)`. Difficulty is constrained to 1–10. `checkpoint` is null for assessments created before roadmaps. |
| `AssessmentQuestion` | UUID, number 1–10, skill, checkpoint topic, type, difficulty, text, options JSON, and the protected `correct_answer` and `explanation`, plus a normalized fingerprint. |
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

## Checkpoint scope

Each assessment covers only the student's active roadmap checkpoint:

- **Prompt:** the prompt lists the checkpoint's `allowed_topics` and `allowed_skills` and forbids future checkpoints, unrelated technologies and using the career role as scope.
- **Validation:** every question must name a `topic` from the checkpoint's topics and a `skill` from its skill keys. Supporting skills such as Problem Solving are not allowed unless the checkpoint lists them. Out-of-scope questions are rejected and the AI is called again, within the attempt limit.
- **Publication:** if the checkpoint completed while the AI was generating, publication is refused with `GENERATION_CONFLICT`.

The backend can check the declared topic and skill, but not whether the question text truly stays on that topic.

## Last-exam-only memory and question uniqueness

The rule is to prevent repeats of the last exam, not to guarantee uniqueness across a student's whole history:

- **AI context:** the AI receives the most recent submitted exam for the active checkpoint, including its questions, topics, skills, selected and correct answer text, correctness, difficulty and score. The prompt omits old explanations and skips duplicate question text in the separate avoidance list. Server-side repetition checks still use the same history.
- **Exact repeats:** a SHA-256 of the normalized question text (NFKC, case-folded, punctuation removed, whitespace collapsed). It is checked against the immediately preceding exam (even if it was never submitted, because the student saw it) and the last submitted exam for the checkpoint.
- **Close paraphrases:** a Jaccard similarity of content words, with a threshold of 0.8, against the same questions and within the new assessment. This is a lexical safeguard, not a guarantee of semantic uniqueness.
- **Older questions:** a question from an older exam may appear again. The former lifetime unique constraint on `(student, target_role, fingerprint)` was removed in migration `0003_checkpoint_scope`.
- **Retries:** repeated candidates are fed back to the model as `avoid_questions` on the next attempt.
- **Attempt limit.** `ASSESSMENT_MAX_GENERATION_ATTEMPTS` (default 3) caps candidate attempts in OpenRouter-only mode. In DeepSeek-first mode it caps primary candidate attempts at two, with one extra request reserved for an eligible fallback. If all candidates fail validation, the API returns `AI_GENERATION_FAILED` (503) and publishes nothing.

## AI providers

The [provider selector](apps/ai_engine/providers.py) defaults to OpenRouter when the provider settings are absent. Set `AI_PRIMARY_PROVIDER=deepseek` to use DeepSeek first and `AI_FALLBACK_PROVIDER=openrouter` to enable fallback. Use `AI_FALLBACK_PROVIDER=none` for a single-provider deployment. Both providers run from Django and use the same application validators and atomic publication logic.

DeepSeek uses `https://api.deepseek.com/chat/completions` with bearer authentication and defaults to `deepseek-flash`. The adapter disables thinking, keeps `safety_check=high`, and includes the existing JSON schema in the prompt. It omits `response_format` because a synthetic request with high safety review returned HTTP 400 with `json_object`, then returned HTTP 200 and valid JSON when that field was omitted. The shared parser still requires a JSON object. OpenRouter keeps its configured model and structured-output request. Django checks all ten questions, checkpoint scope, difficulty, options, answer keys, explanations, and duplicates for both providers. [DeepSeek API reference](https://api-docs.deepseek.com/api/create-chat-completion/) · [DeepSeek content safety](https://api-docs.deepseek.com/guides/safety/)

| DeepSeek-first outcome | Behavior |
| --- | --- |
| Valid response | Use DeepSeek and end provider selection. |
| Rate limit, temporary service error, connection error, or timeout | Try OpenRouter once if time remains. |
| Empty, truncated, malformed, or invalid content | Allow one DeepSeek recovery attempt if the configured attempt count and budget permit. If still unusable, try OpenRouter once and apply the same validator. |
| Missing configuration, rejected credentials, insufficient balance, invalid provider request or model, unverified TLS certificate, or content refusal | End the request with a controlled API error. |
| Application input, authorization, quota, lease, or database failure | Keep the existing application response. Provider fallback only handles provider or output failures. |

Each assessment or roadmap request uses one 90-second default AI budget, capped at 110 seconds. With fallback enabled, DeepSeek gets up to 60% of the remaining budget. A temporary failure can hand off sooner, and OpenRouter gets the remaining time up to its existing per-attempt timeout. The DeepSeek-first path has at most two primary requests and one fallback request. OpenRouter-only mode retains its configured transport retry limits. Both clients refuse redirects, cap responses at 2 MiB, and use bounded socket reads. Cold starts, upstream network handling, and database work can add to end-to-end latency. A timed-out provider may still finish processing and bill for its request. The application counts only a published assessment toward the student's daily allowance.

The assessment prompt includes role, domain, experience level, difficulty, the active checkpoint, and limited question and answer context from the most recent submitted exam for that checkpoint. Roadmaps use role-level data. Learning topics use role, skill, and level. Names, account credentials, uploaded documents, and contact details are excluded. Enabling DeepSeek adds an external recipient for this assessment and role context. Review applicable provider terms and data-handling requirements before enabling it for production students.

Look for `maverick.ai` events in backend logs. Failed attempts include the exact upstream `provider_status` when available, an allowlisted `provider_reason`, and the existing `ai_error` classification. When a provider reports an error inside an HTTP 200 response, `provider_error_status` records the distinct numeric status from the error object. Unknown rejections use `request_rejected`. Correlate these lines with the assessment response's `X-Request-ID`. Prompts, raw provider responses, answer keys, and credentials are excluded. See the [local and Render setup and rollback instructions](DEPLOYMENT.md#configure-ai-providers).

Question skills use the learning-resource vocabulary, because roadmap checkpoints store canonical skill keys. The validator maps names like "Python Fundamentals" to `Python` and rejects skills outside the checkpoint. Submitted answers feed the per-skill learning stages described in [LEARNING_RESOURCES.md](LEARNING_RESOURCES.md), and the skill-gap report described in [ROADMAPS.md](ROADMAPS.md).

## API

All endpoints require `Authorization: Bearer <access>`. Every query is scoped to the authenticated student, and other students' IDs return 404. Unknown request fields are rejected, including `score`, `student_id`, `difficulty_level` and `is_correct`.

| Method and path | Description |
| --- | --- |
| `POST /api/v1/assessments/generate/` | Body `{}` or `{"target_role": "Backend Developer"}`, which must match the profile's role. 201 with the assessment and `daily_usage`. |
| `GET /api/v1/assessments/{id}/` | Questions and options. Each question has `answer: null` until it is answered; answered (locked) questions include their result so an assessment can be resumed. Overdue assessments are marked `expired`. |
| `GET /api/v1/assessments/overview/` | One call for the assessments page: `can_start` and `blocked_reason` (`ONBOARDING_REQUIRED`, `ROADMAP_REQUIRED`, `ROADMAP_COMPLETED`, `DAILY_ASSESSMENT_LIMIT_REACHED`), target role, active checkpoint (title, topics, skills), next difficulty, stats (`completed`, `average_score`, `best_score`, `in_progress`), `career_growth_score`, `daily_usage`, `active_assessment_id` (to resume) and the 50 most recent assessments with no answer keys. |
| `POST /api/v1/assessments/{id}/answer/` | `{"question_id": "...", "selected_answer": "A"}`. Answers one question. The answer is locked (`409 ALREADY_ANSWERED` on a second attempt), and the response reveals `is_correct`, `correct_answer` and `explanation` for that question only, plus `answered_count`. The answer that completes the assessment also scores it, awards growth and updates checkpoint progress, and the response includes `status: "completed"` and `result`. Limited to 300 requests per hour. |
| `POST /api/v1/assessments/{id}/submit/` | `{"answers": [{"question_id": "...", "selected_answer": "A"}, ...]}` with exactly 10 unique answers belonging to this assessment. 200 with result and review. |
| `GET /api/v1/assessments/{id}/result/` | Result and 10-item answer review. 409 `NOT_SUBMITTED` before submission. |
| `GET /api/v1/assessments/history/` | Paginated (`page`, `page_size` ≤ 50), newest first, with no answer keys. |
| `GET /api/v1/assessments/growth/` | `career_growth_score`, `previous_score`, `total_growth_points_earned`, `assessment_count`, `by_role` and `recent_history`. |
| `GET /api/v1/assessments/daily-usage/` | `{daily_limit, tests_used, tests_remaining, reset_at}`. |

Pre-submission question shape:

```json
{"question_id": "uuid", "question_number": 1, "skill": "Python", "topic": "decorators",
 "question_text": "...", "options": {"A": "...", "B": "...", "C": "...", "D": "..."}}
```

Assessment, result and history responses also include `"checkpoint": {"checkpoint_id": 41, "title": "Web Fundamentals"}`, or `null` for assessments created before roadmaps.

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
| `ROADMAP_REQUIRED` | 409 | The student has no roadmap for their target role. No daily attempt is used. |
| `ROADMAP_COMPLETED` | 409 | Every checkpoint of the roadmap is complete, so there is no active checkpoint to assess. |
| `DAILY_ASSESSMENT_LIMIT_REACHED` | 429 | The daily limit is used up. |
| `GENERATION_IN_PROGRESS` | 409 | Another generate request for this student is still running. |
| `GENERATION_CONFLICT` | 409 | A concurrent change was detected while publishing. Retry. |
| `AI_UNAVAILABLE` | 503 | The AI provider is not configured or not reachable. |
| `AI_TIMEOUT` | 503 | The provider timed out before an assessment could be created. |
| `AI_OUTPUT_TRUNCATED` | 503 | The provider reached its completion limit before returning a complete assessment. |
| `AI_RATE_LIMITED` | 503 | The AI provider is rate-limiting requests. |
| `AI_GENERATION_FAILED` | 503 | No valid, unique set of questions was produced. |
| `INVALID_ANSWERS` | 400 | The submitted answers are incomplete, duplicated or belong to another assessment. |
| `ALREADY_SUBMITTED` | 409 | The assessment was already submitted. |
| `ALREADY_ANSWERED` | 409 | That question was already answered; answers cannot be changed. |
| `ASSESSMENT_EXPIRED` | 409 | The assessment expired before submission. |
| `NOT_SUBMITTED` | 409 | Results were requested before submission. |
| `NOT_FOUND` | 404 | The assessment doesn't exist or belongs to another student. |

Rate limits, in addition to the daily cap: generation is limited to 10 requests per hour and submission to 60 per hour per user.

## Configuration

| Variable | Default |
| --- | --- |
| `AI_PRIMARY_PROVIDER` | `openrouter` unless explicitly set to `deepseek` |
| `AI_FALLBACK_PROVIDER` | `openrouter` with DeepSeek primary, or `none` |
| `DEEPSEEK_API_KEY` | Required when DeepSeek is selected |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | `deepseek-flash` |
| `DEEPSEEK_TIMEOUT_SECONDS` | 60, subject to the shared budget |
| `DEEPSEEK_MAX_OUTPUT_TOKENS` | 8192 |
| `OPENROUTER_API_KEY` | Required when OpenRouter is primary or fallback |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` |
| `OPENROUTER_MODEL` | `meta/muse-ember-1.1:free` |
| `OPENROUTER_TIMEOUT_SECONDS` | 60, per HTTP attempt |
| `OPENROUTER_MAX_RETRIES` | 2 |
| `OPENROUTER_MAX_OUTPUT_TOKENS` | 6000 |
| `ASSESSMENT_TIMEZONE` | `Asia/Kolkata` |
| `ASSESSMENT_DAILY_LIMIT` | 5 |
| `ASSESSMENT_EXPIRY_MINUTES` | 60 |
| `ASSESSMENT_GENERATION_TIMEOUT_SECONDS` | 90 for all providers combined, capped at 110 |
| `ASSESSMENT_MAX_GENERATION_ATTEMPTS` | 3 |

Generation runs inside the request, because no background worker is approved. `backend/gunicorn.conf.py` raises gunicorn's worker timeout to 120 seconds, above the generation budget. See [DEPLOYMENT.md](DEPLOYMENT.md).

Assessment requests for Muse Ember 1.1 use low reasoning effort to reserve completion tokens for the structured questions and explanations. The configured output limit, question difficulty and validation rules still apply.

Generation refuses to start while the student has an unexpired active assessment. A browser that loses the creation response can recover it through the overview and detail endpoints. The browser checks automatically after an ambiguous response and offers a read-only status check when those checks end. A Django generation rejection with `generation_failed: true` confirms that this request published no assessment and allows a manual retry without polling.

For latency diagnosis, match the POST response's `X-Request-ID` with `maverick.assessments` log entries. Phase timings cover authentication, eligibility, context, prompt construction, provider calls, validation, deduplication, publication and API dispatch up to response construction. The browser Performance timeline includes an `assessment: questions received to React commit` measurement. These diagnostics omit student identifiers, prompts, responses and answer keys. Compare server dispatch with the browser's request duration to investigate proxy and cold-start overhead. On Render behind Vercel, retain the default 90-second generation budget unless measurements support a different budget that leaves time for startup and database work within the 120-second proxy limit.

## Local setup

```powershell
Set-Location backend
.\.venv\Scripts\python.exe manage.py migrate assessments --settings=config.settings.development
```

Confirm that `DATABASE_URL` points at a development database before migrating.
