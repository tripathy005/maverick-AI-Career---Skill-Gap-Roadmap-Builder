# Learning resources

PostgreSQL serves the authenticated resource APIs. The collector reads completed onboarding profiles for active accounts and groups their searches using the stored career-domain and job-role identifiers and curated skills. Role resources are shared, while each user's recommendations are ranked for their own skills, proficiency, objective, and preparation window. A new user with completed onboarding can use the pool immediately. Recommendation reads and onboarding never start Apify.

The existing Apify adapter runs `apify/google-search-scraper` using organic results, one search page per query, and disabled AI and website content add-ons. The adapter sends allowlisted technical terms and role labels with bounded query, time, retry, and spending limits. Collection requests use the same adapter entry point. A future adapter can implement `collect(queries, charge_limit)` and supply a provider identifier. [Apify Actor input schema](https://apify.com/apify/google-search-scraper/input-schema)

## Database model and publication

- `Resource` stores one stable identity per platform and external ID, a unique canonical URL, first and last collection timestamps, and a pointer to the latest published snapshot. Videos use the YouTube video ID, playlists use a separate playlist identity and format, and courses use their approved platform and canonical path.
- `ResourceSnapshot` stores typed title, description, format, difficulty, pricing, availability, original URL, query, and position. Its normalized JSON holds optional fields such as channel, thumbnail, duration, view count, publication date, language, instructor, certification, price, currency, and rating. Fields without evidence remain null or unknown.
- `RoleResource` and `SkillResource` map each shared resource to applicable roles and skills. Existing `ProfileResult`, `Recommendation`, and `ProfilePublication` models retain versioned results, rank, matched skills, and the active result pointer.
- `CollectionRun` stores provenance, mode, outcome, and a restricted organic-results audit sample. Accepted snapshots retain bounded provider fields in a separate JSON column. Original metadata is limited to 12 KB of field values per record and the run audit samples up to 100 records. Each collection clears raw payloads older than 30 days. Normalized records and recommendation history remain. Neither raw field is part of the REST or S3 dataset contract.
- `CollectionRequest` represents shared work. `SearchSubscription` gives each requesting profile its own polling ID. A partial unique constraint prevents concurrent pending or running jobs with equivalent requirements. A PostgreSQL lease fences publication. Recommendation pointers, shared mappings, and the queued job outcome commit together on successful collection.

A playlist is supplementary and contributes zero to the individual-video target. Courses may be free, paid, or unknown and can additionally be certification-oriented or project-based. The collector validates HTTPS links against platform and route allowlists and uses search metadata only. Playback, enrollment, and availability usually remain unverified.

## Configuration

Set `APIFY_API_TOKEN` in the ignored backend `.env`. Keep the existing Django and PostgreSQL configuration.

| Variable | Default |
| --- | --- |
| `APIFY_ACTOR_ID` | `apify/google-search-scraper` |
| `APIFY_COUNTRY_CODE`, `APIFY_LANGUAGE_CODE` | `in`, `en` |
| `APIFY_ACTOR_TIMEOUT_SECONDS` | 240 per Actor run of at most 10 queries (up to 300). 120 was too short for the scheduled run. |
| `APIFY_MAX_RESULTS_PER_QUERY` | 10 organic records |
| `APIFY_MAX_CHARGE_USD` | 0.25 total across each collection's Actor batches. Apify rejects a per-run ceiling below $0.50 for this Actor, so each run is sent with at least that; the real cost is one results page per query. |
| `LEARNING_RESOURCE_MAX_QUERIES` | 30 fresh queries per collection, including supplemental queries (about $0.14 at most) |
| `LEARNING_QUERY_REUSE_HOURS` | 240. A query already paid for and published within this window is not run again; its resources stay in the shared pool. 0 disables reuse. |
| `LEARNING_RESOURCE_MIN_VIDEOS`, `LEARNING_RESOURCE_MIN_COURSES` | 5 each |
| `LEARNING_RESOURCE_SEARCH_USER_LIMIT` | 3 new request subscriptions per user per rolling 24 hours |
| `LEARNING_RESOURCE_SEARCH_GLOBAL_LIMIT` | 20 new or currently active collection jobs over a rolling 24-hour admission window |
| `LEARNING_TOPIC_MAX_AI_CALLS` | 10 AI calls per refresh, each covering up to 8 (role, skill, level) combinations |
| `LEARNING_TOPIC_TIMEOUT_SECONDS` | 300, the total time budget for topic planning |
| `LEARNING_TOPIC_TTL_DAYS` | 7, after which cached topics are regenerated |

Learning resources are stored only in PostgreSQL. Nothing from this pipeline is written to S3, which is reserved for user-uploaded files (resumes and certificates). Collection publishes relevant partial coverage and retains an earlier sufficient personalized result for the same role.

## Daily refresh: assessment stages and AI topic planning

`refresh_learning_resources` (without `--dry-run` or `--check-config`) runs four steps:

1. **Skill stages, with no AI.** `apps/assessments/skill_stages.py` reads each eligible student's answers from their 10 most recent completed assessments for their current role, and stores one `SkillStage` row per skill.
   - Difficulty levels 1–3 count as beginner, 4–6 as intermediate and 7–10 as advanced.
   - A level counts as mastered at 70% or more correct with at least 3 answers at that level. The stage is then the next level up, so a student who aced Python basics gets intermediate Python resources.
   - A skill is marked weak below 50% overall, and weak skills are searched first.
   - Skills with fewer than 3 answers keep the self-reported onboarding level.
   - Stages describe what to learn next. They are not proof of mastery.
2. **AI topics.** For each distinct (role, skill, level) among the students' top five skills, `topics.py` uses the [configured AI provider](ASSESSMENTS.md#ai-providers) to generate validated topics such as `decorators` or `generators`. The existing GitHub Actions job supplies OpenRouter settings, so it continues using OpenRouter. A manually run collection inherits its backend process environment.
   - Up to 8 combinations are sent per AI call, with at most `LEARNING_TOPIC_MAX_AI_CALLS` calls within `LEARNING_TOPIC_TIMEOUT_SECONDS`.
   - Each topic must be 1–5 plain words, with no URLs, quotes, colons or search operators, and not just the skill name.
   - Results are cached in `TopicPlan` and shared by every student at the same stage. They are refreshed after `LEARNING_TOPIC_TTL_DAYS`.
   - Failures keep the previous cache. If the AI is unavailable, collection continues with the standard templates.
3. **Queries.** `personalization.plan_for` builds four category searches per skill, placing the cached AI topic (if any) into fixed templates:

   | Category | Template |
   | --- | --- |
   | Playlist | `site:youtube.com/playlist <skill> <topic> <level> playlist` |
   | One-shot video | `site:youtube.com/watch <skill> <topic, or the role> <level> one shot full course` |
   | Paid course | `site:udemy.com/course <skill> <topic> <level> course` |
   | Free course | `site:freecodecamp.org/learn <skill> <level>` |

   The top 3 skills get all four categories in the first round. The fallback round adds a one-shot video and a course for skills 4–7, plus a second-topic video and a free edX course (`site:edx.org/learn … free course`) for the top 5 skills.

   The AI never writes queries, so the site allowlists, query budget and query sharing are unchanged. Normalization tags one-shot and full-course videos with the format `one_shot`. Pricing comes from explicit text, falling back to the platform only when the text has no pricing words: freeCodeCamp is free and Udemy is paid.
4. **Collection.** The existing Apify collection, publishing and per-student ranking are unchanged. Ranking now uses the demonstrated level when one exists.

Use `--skip-ai-topics` to run without AI calls. Dry runs neither refresh stages nor call the AI. On-demand search requests reuse the stored stages and cached topics.

Assessment questions are tagged with the same skill names. The assessment prompt receives `allowed_skills`, and the server maps or rejects any other skill names, so assessment results line up with search planning.

### Cost: what a scheduled run pays for

The Google search scraper charges **$0.0045 per query** (free tier, read from Apify on 2026-12-17). A full plan for 10 students in 6 roles is about 89 first-round queries, or $0.40 if all were re-run, which is $12 per month and more than a $5 Apify plan. Two settings keep the run inside the plan:

- **At most `LEARNING_RESOURCE_MAX_QUERIES` (30) fresh queries per run.** The plan is ordered so every student's first skill is covered first.
- **A query already paid for is skipped for `LEARNING_QUERY_REUSE_HOURS` (10 days).** Paid queries are recorded in `CollectedQuery`, but only after the run published. Resources found earlier stay in the shared pool, so recommendations are still rebuilt every day from the whole pool plus whatever new queries returned. The first plan is therefore covered over about 3 days and then costs about $1 per month.

`refresh_learning_resources --dry-run` prints how many queries are due and the estimated cost.

### Why the scheduled run failed on 14–17 December

Every scheduled run failed with `actor_failed` after about 122 seconds. The scheduled plan sent batches of 25 queries that exceeded the 120-second Actor run timeout, and one failed batch failed the whole run and discarded the batches already fetched. Single-student runs were small enough to finish. The batch size is now 10, the run timeout is 240 seconds, the collection window is 25 minutes, and a batch that does not finish is skipped (its queries are retried by a later run). The run fails only if every batch fails.

### Scheduling at 06:00 IST

The daily refresh runs as a free GitHub Actions scheduled workflow, [`.github/workflows/daily-learning-refresh.yml`](../.github/workflows/daily-learning-refresh.yml). It runs on GitHub's machines and connects directly to the Neon database. It doesn't use the Render web service, so Render's free plan and gunicorn's timeout don't affect it. The same workflow also runs the job refresh as a separate job; see [JOB_OPPORTUNITIES.md](JOB_OPPORTUNITIES.md).

| Setting | Value |
| --- | --- |
| Schedule | `30 0 * * *` (00:30 UTC = 06:00 IST). GitHub can start scheduled runs 10–30 minutes late. |
| Commands | `refresh_learning_resources --check-config`, then `refresh_learning_resources`, then `process_learning_resource_requests` |
| Settings module | `config.settings.jobs`: the base settings without production's web-only checks (hosts, CORS, Gmail) |
| Repository secrets | `DATABASE_URL`, `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `APIFY_API_TOKEN`, `OPENROUTER_API_KEY`. Copy the same values from the Render web service. |
| Other settings | Written in the workflow file: `APIFY_ACTOR_TIMEOUT_SECONDS`, `LEARNING_RESOURCE_MAX_QUERIES` and `LEARNING_QUERY_REUSE_HOURS`. GitHub never reads `backend/.env`, so a value there does not affect the workflow. |

- GitHub runs scheduled workflows only from the default branch (`main`), and turns them off after 60 days without repository activity.
- Run the workflow manually from the Actions tab with **Run workflow**. A manual run is a dry run unless you clear **dry_run**.
- The workflow doesn't run migrations. Apply new migrations to Neon before the next 06:00 run.
- The refresh exits with an error when no student has completed onboarding, so the run shows as failed until real students exist.

## PowerShell setup and testing

Run from the repository root. Activate whichever existing virtual environment the project uses. The commands below use the backend-local environment.

```powershell
Set-Location backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python manage.py check --settings=config.settings.development
python manage.py makemigrations --check --dry-run --settings=config.settings.development

# Confirm DATABASE_URL points to your intended development PostgreSQL database first.
python manage.py migrate learning_resources --plan --settings=config.settings.development
python manage.py migrate learning_resources --settings=config.settings.development
```

Migration `0002_shared_resources_and_search` is additive. It copies normalized fields from existing snapshots and seeds role mappings for historical published results whose onboarding version still matches. Historical snapshots for changed profiles are kept. Fresh collection can supply the current role's resources.

```powershell
python manage.py refresh_learning_resources --check-config --settings=config.settings.development
python manage.py refresh_learning_resources --dry-run --settings=config.settings.development

# Replace 123 with an active user who has completed onboarding.
python manage.py refresh_learning_resources --dry-run --user-id 123 --settings=config.settings.development
python manage.py refresh_learning_resources --user-id 123 --settings=config.settings.development

# Collect for all eligible users who selected this domain and role.
python manage.py refresh_learning_resources --dry-run --career-domain software_development --job-role backend_developer --settings=config.settings.development
python manage.py refresh_learning_resources --career-domain software_development --job-role backend_developer --settings=config.settings.development

# Full refresh. This is the command for the planned 06:00 IST schedule.
python manage.py refresh_learning_resources --settings=config.settings.development

# Process up to one pending request. Repeat to process additional requests.
python manage.py process_learning_resource_requests --settings=config.settings.development

# Verify published records by resource kind and format.
python manage.py shell --settings=config.settings.development -c "from apps.learning_resources.models import Resource; from django.db.models import Count; print(list(Resource.objects.filter(latest_snapshot__isnull=False).values('kind','latest_snapshot__content_format').annotate(total=Count('pk')).order_by('kind','latest_snapshot__content_format')))"
```

Configuration checks and dry runs make no provider requests or writes. Other collection commands may spend Apify credits. The full refresh marks pending requests complete when their requirements are already covered. Other pending jobs need the processing command. The future 06:00 IST schedule corresponds to 00:30 UTC. The schedule and automatic request execution require deployment configuration.

For the automated suite, provide a URL for a **dedicated PostgreSQL test server or test-only PostgreSQL instance**. The Django test runner must be able to create and drop its temporary test database. External provider requests are mocked.

```powershell
# Set MAVERICK_TEST_DATABASE_URL to the dedicated test connection in your shell first.
$env:DATABASE_URL = $env:MAVERICK_TEST_DATABASE_URL
if (-not $env:DATABASE_URL) { throw 'Set MAVERICK_TEST_DATABASE_URL to a dedicated PostgreSQL test connection.' }
python manage.py test --noinput --settings=config.settings.development
```

## Saved, in-progress and completed resources

Recommendations are rebuilt by the daily refresh. The new list replaces the old one in a single transaction, only after the new collection is ready. A student's own activity is stored separately, in `StudentResource`, and is never touched by the refresh:

- **The row:** one row per (student, resource), with `saved`, `status` (`not_started`, `in_progress` or `completed`), `saved_at`, `started_at`, `completed_at` and `last_opened_at`.
- **Untouched resources:** a row that is neither saved nor started is deleted, so untouched resources leave no trace.
- **Kept resources:** `Resource` is referenced with `PROTECT`. A saved or started resource therefore stays available until the student removes it, even after it drops out of the daily recommendations.

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| POST | `/api/v1/resources/{id}/activity/` | `{"action": "save"}`, `"unsave"`, `"start"` or `"complete"` | The student's new state, plus the resource `url` to open |
| GET | `/api/v1/resources/library/` | None | `in_progress` (Continue learning, most recently opened first), `saved` (newest first), and `stats` with `completed`, `completed_this_week`, `in_progress` and `saved` |

- **Start:** `start` is sent when the student clicks Start Learning, Continue or Open. It marks the resource in progress and records the visit. A completed resource stays completed.
- **Complete:** `complete` marks a resource completed.
- **Completed this week:** counted from Monday 00:00 in `ASSESSMENT_TIMEZONE`.
- **Recommendation items:** every recommendation item also returns `saved` and `progress_status` for the caller.
- **No learning time:** total learning time is not tracked, because the platform cannot see how long a student spends on an external site.

`POST /api/v1/resources/search/` now starts the queued collection at once in a background thread of the web process (`background.py`), and polling the status restarts a request that is still pending. A student with no published resources therefore doesn't wait for the 06:00 refresh.

## Postman API contract

Set `baseUrl` to your backend URL, for example `http://127.0.0.1:8000`. Sign in using `POST {{baseUrl}}/api/v1/auth/login/` and use the existing authentication flow to obtain an access token. For resource endpoints send `Authorization: Bearer {{accessToken}}` and `Accept: application/json`. For the search POST also send `Content-Type: application/json`.

| Method | Path | Body | Success |
| --- | --- | --- | --- |
| GET | `/api/v1/resources/recommendations/` | None | 200, paginated videos and courses |
| GET | `/api/v1/resources/videos/?resource_type=video&difficulty=beginner&skill=Python` | None | 200, paginated matches |
| GET | `/api/v1/resources/courses/?pricing=free&platform=coursera` | None | 200, paginated matches |
| POST | `/api/v1/resources/search/` | `{}` | 200 with recommendations if covered, or 202 with the caller's collection status |
| GET | `/api/v1/resources/search/{{requestId}}/` | None | 200 with the caller's collection status |

The three GET lists support `page` (20 results per page), `skill`, `difficulty`, `platform`, `pricing`, and `resource_type`. Values for `resource_type` are `video` (individual), `playlist`, `one_shot`, `course`, `certification`, and `project`. Coverage counts describe the overall personalized selection before filters.

Example response before any collection for a completed profile.

```json
{
  "count": 0,
  "next": null,
  "previous": null,
  "results": [],
  "success": true,
  "status": "pending",
  "dataset_version": null,
  "last_successful_refresh": null,
  "stale": false,
  "career_domain": "software_development",
  "job_role": "backend_developer",
  "video_count": 0,
  "course_count": 0,
  "minimum_videos": 5,
  "minimum_courses": 5,
  "can_request_search": true,
  "collection_status": null
}
```

When coverage is sufficient, `status` is `available`. Partial coverage after an attempt returns `insufficient_resources` with suitable stored results, if any. `collection_status` is null or the latest matching request status for this user. Each resource includes its stable ID, canonical `url`, original URL where available, type, format, platform, collection timestamps, metadata, rank, and matched skills.

Example 202 response from Search Resources. Use the returned ID for polling and reread the recommendations endpoint after completion or an insufficient result.

```json
{
  "success": true,
  "request_id": "b5da0e31-10a1-462a-9d96-3b023ca87594",
  "status": "pending",
  "created_at": "2026-12-12T06:30:00Z",
  "started_at": null,
  "finished_at": null
}
```

Polling returns the same fields with status `pending`, `running`, `completed`, `insufficient_resources`, or `failed`. An equivalent repeat by the same user returns the existing polling ID. Different subscribers to the same work receive separate polling IDs.

| Code | Condition |
| --- | --- |
| 400 | Invalid filter, malformed request, or nonempty search body |
| 401 | Missing or invalid access token |
| 404 | Unknown page or request ID, including an ID owned by another user |
| 409 | `onboarding_required` on resource reads and search submission, or `profile_changed` if onboarding changes during submission |
| 429 | Search admission or API throttle limit reached |
