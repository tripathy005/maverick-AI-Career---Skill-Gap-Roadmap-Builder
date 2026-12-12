# Job opportunities

The `job_opportunities` Django app collects and publishes shared role-based vacancies to PostgreSQL. JWT-authenticated endpoints use the caller's completed onboarding profile to scope reads. Collection and on-demand execution use an independent PostgreSQL lease and queue. A failure in either scraper leaves the other scraper's publication intact.

## Google Jobs Actor status

`APIFY_JOBS_ACTOR_ID` is blank until an Actor is selected. The collection command rejects unregistered Actors before making network requests. Dry runs, APIs, and mocked tests work without an Actor or network credentials.

For a selected Actor, verify its official ID, input and dataset schemas, location and country support, pagination, pricing, authentication, and data-use restrictions. Implement its adapter in `provider.py` and register it by its verified ID. Use the existing Apify token and bounded HTTPS transport where applicable. Its adapter must enforce the supplied deadline, cumulative charge ceiling, result caps, and retry policy. The internal `collect(searches, settings, deadline=...)` contract returns a list keyed by each requested `Search`. Its fields are application-defined and covered by fixtures, not a Google Jobs dataset schema. See [normalization.py](apps/job_opportunities/normalization.py) for the accepted normalized record keys.

## Storage, ranking, and freshness

- `Job` stores filterable title, company, location, employment, work mode, experience, salary, availability, and collection timestamps. `JobIdentity` maps provider IDs and vacancy-specific canonical links to a stable ID. When neither is available, a conservative content fingerprint distinguishes similar vacancies. Ambiguous conflicting identities stay separate.
- `JobSnapshot` stores the historical normalized listing, application links, location, qualifications, salary and posting context, original search terms, and bounded provider metadata. `JobRole` and `JobSkill` store shared associations. Provider metadata is restricted to internal storage and cleared after 30 days during collection. Vacancy records and history remain.
- `JobRecommendation` records per-profile ranking at publication. Reads rank the current shared pool against current onboarding, which also covers newly onboarded users. Rank reflects freshness, experience, career objective, self-reported proficiency and skills, and explicitly listed qualifications. Only explicitly required skills can appear in `skills_not_listed_in_profile`.
- `JobRun` records independent outcomes and statistics. A PostgreSQL lease prevents overlapping job collections, and one transaction publishes updates, mappings, recommendation versions, and the queued request outcome. External requests occur outside the publication transaction.
- `JobRequest` deduplicates active work with equivalent requirements. `JobSubscription` gives each requester a private polling ID. The queue worker checks for sufficient fresh jobs before collecting.
- Freshness is based on collection time. Stale jobs are labeled and do not satisfy the fresh coverage threshold. Explicit provider expiry and passed application deadlines exclude listings from normal reads. Absence in a later search does not expire a job. Date-only deadlines use the end of the stated UTC date. Unknown availability stays unknown. The backend does not visit application URLs or verify open positions.
- Learning-resource listings continue to read PostgreSQL, with the same database-only and optional private S3 modes. See [Learning resources](LEARNING_RESOURCES.md).

## Environment variables

| Variable | Default |
| --- | --- |
| `APIFY_JOBS_ACTOR_ID` | Blank pending Actor selection |
| `APIFY_API_TOKEN` | Existing server-only Apify token |
| `JOB_SEARCH_COUNTRY`, `JOB_SEARCH_LOCATION` | `IN`, `India` |
| `JOB_MAX_QUERIES` | 100 base and supplemental searches per collection |
| `JOB_MAX_RESULTS_PER_ROLE` | 30 unique jobs collected per role per run |
| `JOB_MIN_FRESH_RESULTS` | 5 fresh jobs compatible with reported experience |
| `JOB_FRESHNESS_HOURS` | 24 |
| `JOB_MAX_CHARGE_USD` | 0.25 per collection, shared by query phases |
| `JOB_TIMEOUT_SECONDS` | 120 seconds per collection |
| `JOB_SEARCH_USER_LIMIT`, `JOB_SEARCH_GLOBAL_LIMIT` | 3 new subscriptions per user and 20 recent or active jobs globally |
| `LEARNING_RESOURCE_STORAGE_MODE` | Set `database` for the learning-resource database-only workflow in development |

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
$env:LEARNING_RESOURCE_STORAGE_MODE = 'database'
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

Poll the returned ID until `completed`, `insufficient_results`, or `failed`; `pending` and `running` remain in progress. Refresh recommendations after either successful or insufficient collection. Queued requests stay pending while a verified Actor adapter and queue execution are unavailable.

| HTTP status | Meaning |
| --- | --- |
| 400 | Invalid recognized filter, malformed JSON, or nonempty search body |
| 401 | Missing or invalid JWT |
| 404 | Unknown page or inaccessible listing or request ID |
| 409 | Onboarding required or changed during submission |
| 429 | Search quota or REST throttle reached |

