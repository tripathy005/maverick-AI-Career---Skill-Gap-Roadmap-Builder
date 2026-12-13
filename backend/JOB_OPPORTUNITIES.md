# Job opportunities

The `job_opportunities` Django app collects and publishes shared role-based vacancies to PostgreSQL. JWT-authenticated endpoints use the caller's completed onboarding profile to scope reads. Collection and on-demand execution use an independent PostgreSQL lease and queue. A failure in either scraper leaves the other scraper's publication intact.

## Jobs Actor: `agentx/all-jobs-scraper`

The registered Actor is the third-party Apify Actor [`agentx/all-jobs-scraper`](https://apify.com/agentx/all-jobs-scraper). Its adapter is [agentx_adapter.py](apps/job_opportunities/agentx_adapter.py). Set `APIFY_JOBS_ACTOR_ID=agentx/all-jobs-scraper`. If the variable is blank, scraping is disabled, and other Actor IDs are rejected before any network request.

The input and dataset schemas were verified on 2026-12-13 from the Actor's published build:

- **Input:** one Actor run per search. The run receives `keyword` (role title plus an optional modifier such as "internship"), `country` (a country name, so `JOB_SEARCH_COUNTRY=IN` is sent as "India"), `platforms` (`JOB_PLATFORMS`, default LinkedIn, Indeed and Naukri.com) and `max_results` (rows *per platform*, set to an equal share of `JOB_RESULTS_PER_SEARCH`). It also receives `posted_since` (the last 30 days) and `job_type` (`internship` for internship searches, otherwise `all`). Only India is mapped today. Add other countries to `COUNTRY_NAMES` after checking the Actor's country list.
- **Cost control:** pricing is pay per event, a start fee per run plus a fee per dataset item, about $0.0035 at the free tier. `JOB_MAX_CHARGE_USD` is split across the runs of a batch. Each run is started with `maxTotalChargeUsd`, and `max_results` is sized to fit the budget and `JOB_MAX_RESULTS_PER_ROLE`. A live test search (India, 3 platforms, $0.05 cap) took 32 seconds and returned 8 jobs, 7 of which passed role relevance.
- **Output mapping:** the mapping covers title, `company_name`, `platform_url` and `official_url` (application links), the raw and country `location`, description, `job_type`, `work_mode`/`is_remote`, `job_level` and `experience_range`, salary minimum/maximum/currency/period, `posted_date`, `valid_through`, the comma-separated `skills` and the company industry, website and logo. Contact fields (`emails` and `phones`) are never requested or stored.

The internal `collect(searches, settings, deadline=...)` contract returns a list keyed by each requested `Search`. See [normalization.py](apps/job_opportunities/normalization.py) for the accepted record keys.

## On-demand "Search latest jobs"

`POST /api/v1/jobs/search/` queues a `JobRequest` and returns 202. When the Actor is configured, the view starts [background.py](apps/job_opportunities/background.py), which processes the queue at once in a background thread of the web process and returns without blocking the request. Each process runs at most one draining thread. The PostgreSQL lease still prevents overlapping collections. A request interrupted by a server restart is marked failed when its 15-minute lease expires, and the student can retry.

The frontend polls `GET /api/v1/jobs/search/{id}/` every 5 seconds for up to about 6 minutes. It then reloads recommendations and shows whether the search completed, found too few results, or failed. If a search is still running when the page opens, the page resumes polling. There is no scheduled job refresh. Jobs are collected only on demand, though `refresh_job_opportunities` can still be run manually.

## Storage, ranking, and freshness

- `Job` stores filterable title, company, location, employment, work mode, experience, salary, availability, and collection timestamps. `JobIdentity` maps provider IDs and vacancy-specific canonical links to a stable ID. When neither is available, a conservative content fingerprint distinguishes similar vacancies. Ambiguous conflicting identities stay separate.
- `JobSnapshot` stores the historical normalized listing, application links, location, qualifications, salary and posting context, original search terms, and bounded provider metadata. `JobRole` and `JobSkill` store shared associations. Provider metadata is restricted to internal storage and cleared after 30 days during collection. Vacancy records and history remain.
- `JobRecommendation` records per-profile ranking at publication. Reads rank the current shared pool against current onboarding, which also covers newly onboarded users. Rank reflects freshness, experience, career objective, self-reported proficiency and skills, and explicitly listed qualifications. Only explicitly required skills can appear in `skills_not_listed_in_profile`.
- `JobRun` records independent outcomes and statistics. A PostgreSQL lease prevents overlapping job collections, and one transaction publishes updates, mappings, recommendation versions, and the queued request outcome. External requests occur outside the publication transaction.
- `JobRequest` deduplicates active work with equivalent requirements. `JobSubscription` gives each requester a private polling ID. The queue worker checks for sufficient fresh jobs before collecting.
- Freshness is based on collection time. Stale jobs are labeled and do not satisfy the fresh coverage threshold. Explicit provider expiry and passed application deadlines exclude listings from normal reads. Absence in a later search does not expire a job. Date-only deadlines use the end of the stated UTC date. Unknown availability stays unknown. The backend does not visit application URLs or verify open positions.
- Learning-resource listings continue to read PostgreSQL, which are stored only in PostgreSQL. See [Learning resources](LEARNING_RESOURCES.md).

## Environment variables

| Variable | Default |
| --- | --- |
| `APIFY_JOBS_ACTOR_ID` | `agentx/all-jobs-scraper` (blank disables scraping) |
| `JOB_PLATFORMS` | `LinkedIn,Indeed,Naukri.com` (1 to 5 of the Actor's boards) |
| `JOB_RESULTS_PER_SEARCH` | 10 jobs in total per search batch across all platforms. Each platform is asked for an equal share (`ceil(10 / 3) = 4`), and the results are trimmed to 10 by taking platforms in turn. A batch of supplemental searches shares the same total (for example 3 + 3 + 2 + 2). |
| `APIFY_API_TOKEN` | Existing server-only Apify token |
| `JOB_SEARCH_COUNTRY`, `JOB_SEARCH_LOCATION` | `IN`, `India` |
| `JOB_MAX_QUERIES` | 100 base and supplemental searches per collection |
| `JOB_MAX_RESULTS_PER_ROLE` | 30 unique jobs collected per role per run |
| `JOB_MIN_FRESH_RESULTS` | 5 fresh jobs compatible with reported experience |
| `JOB_FRESHNESS_HOURS` | 24 |
| `JOB_MAX_CHARGE_USD` | 0.25 per collection, shared by query phases |
| `JOB_TIMEOUT_SECONDS` | 120 seconds per collection. 300 is recommended for on-demand runs, because the base and supplemental searches run one after the other. |
| `JOB_SEARCH_USER_LIMIT`, `JOB_SEARCH_GLOBAL_LIMIT` | 3 new subscriptions per user and 20 recent or active jobs globally |

## PowerShell

From the repository root, using the backend-local virtual environment:

```powershell
Set-Location backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check --settings=config.settings.development
python manage.py makemigrations --check --dry-run --settings=config.settings.development

# Confirm DATABASE_URL points to the approved development database.
python manage.py migrate --plan --settings=config.settings.development
python manage.py migrate job_opportunities --settings=config.settings.development
python manage.py refresh_job_opportunities --check-config --settings=config.settings.development

# Plans use eligible PostgreSQL profiles and never contact Apify. Replace 123 with a test user ID.
python manage.py refresh_job_opportunities --dry-run --settings=config.settings.development
python manage.py refresh_job_opportunities --dry-run --user-id 123 --settings=config.settings.development
python manage.py refresh_job_opportunities --dry-run --job-role backend_developer --settings=config.settings.development

# Live commands require a verified Actor adapter and may incur Apify costs.
python manage.py refresh_job_opportunities --user-id 123 --settings=config.settings.development
python manage.py refresh_job_opportunities --job-role backend_developer --settings=config.settings.development
python manage.py refresh_job_opportunities --settings=config.settings.development
python manage.py process_job_collection_requests --settings=config.settings.development

# Inspect counts and outcomes from PostgreSQL without retrieving raw metadata.
python manage.py shell --settings=config.settings.development -c "from apps.job_opportunities.models import Job, JobRun; print(Job.objects.count()); print(list(JobRun.objects.order_by('-started_at').values('id','status','job_count','query_count')[:5]))"

# The future 06:00 IST workflow runs these independently (00:30 UTC).
python manage.py refresh_learning_resources --settings=config.settings.development
python manage.py refresh_job_opportunities --settings=config.settings.development

# Set MAVERICK_TEST_DATABASE_URL to a dedicated TLS PostgreSQL test connection first.
$env:DATABASE_URL = $env:MAVERICK_TEST_DATABASE_URL
if (-not $env:DATABASE_URL) { throw 'Set MAVERICK_TEST_DATABASE_URL to a dedicated test connection.' }
python manage.py test --noinput --settings=config.settings.development
```

Migration `job_opportunities.0001_initial` adds job tables and references existing onboarding profiles. The test runner needs permission to create and drop its isolated test database. Queue processing handles at most one job per invocation and requires separate recurring execution when deployed. No schedule or worker service is installed by this change.

## Postman

Set `baseUrl` and sign in using `POST {{baseUrl}}/api/v1/auth/login/`. Send `Authorization: Bearer {{accessToken}}` and `Accept: application/json`. For the search POST also send `Content-Type: application/json`.

| Method | Path | Body | Response |
| --- | --- | --- | --- |
| GET | `/api/v1/jobs/` | None | 200, paginated listings for the caller's role |
| GET | `/api/v1/jobs/recommendations/` | None | 200, same role pool with personalized ranking and explanations |
| GET | `/api/v1/jobs/{{jobId}}/` | None | 200, a listing and its match information |
| POST | `/api/v1/jobs/search/` | `{}` | 200 recommendation page if covered, otherwise 202 with a polling ID |
| GET | `/api/v1/jobs/search/{{requestId}}/` | None | 200, request status owned by the caller |
| GET | `/api/v1/resources/videos/` | None | 200, independent learning-resource endpoint |
| GET | `/api/v1/resources/courses/` | None | 200, independent learning-resource endpoint |

Jobs GET list filters include `page`, `title`, `company`, `location`, `employment_type`, `work_mode`, `experience_level`, `skill`, `availability`, `freshness`, `posted_since` (ISO date), `salary_min`, and `salary_max`. Salary bounds require a three-letter uppercase `currency` and `salary_period` of `hour`, `day`, `week`, `month`, or `year`. Valid availability filters are `active` and `unknown`. Expired jobs are excluded.

Example recommendation response for an empty role pool:

```json
{
  "count": 0,
  "next": null,
  "previous": null,
  "results": [],
  "success": true,
  "status": "insufficient_results",
  "career_domain": "software_development",
  "job_role": "backend_developer",
  "fresh_job_count": 0,
  "minimum_fresh_jobs": 5,
  "can_request_search": true,
  "collection_status": null
}
```

Records contain `id`, `title`, `company`, structured `location` and `salary`, posting and collection timestamps, `application_links`, source, freshness, availability, and normalized requirements. Recommendations also include `matched_skills`, `skills_not_listed_in_profile`, `experience_compatibility`, `role_relevance`, and `recommendation_reasons`. Render descriptions as text and treat application URLs as external links.

Example 202 and polling body:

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

Poll the returned ID until `completed`, `insufficient_results`, or `failed`; `pending` and `running` remain in progress. Refresh recommendations after either successful or insufficient collection. If `APIFY_JOBS_ACTOR_ID` is blank, queued requests stay pending, because no scraper runs.

| HTTP status | Meaning |
| --- | --- |
| 400 | Invalid recognized filter, malformed JSON, or nonempty search body |
| 401 | Missing or invalid JWT |
| 404 | Unknown page or inaccessible listing or request ID |
| 409 | Onboarding required or changed during submission |
| 429 | Search quota or REST throttle reached |

