# SQL injection security assessment

Reviewed on 13 December 2026 against `482e073` on `frontend/intrigation/satya`.
The assessment covers repository-owned Python and React source, database migrations,
installed production URL configuration, and regression tests against disposable
PostgreSQL. It found zero confirmed SQL injection vulnerabilities in the inspected
application code, so this change adds test coverage and a review standard.

## Coverage and counting

The production Django URL resolver exposes **26 versioned API paths** across
authentication (8), onboarding and documents (7), learning resources (5), jobs
(5), and liveness (1). A path is counted once even when it accepts multiple
methods. Django admin is a separate framework mount. The two development schema
and Swagger paths were absent from the production URL configuration. The Vercel
ATS rewrite exposes three routes backed by a separate service.

The versioned API accepts **60 application field and selector slots**. This
counts reused fields once per input contract, counts nested field names in each
parent schema once, and counts the same certificate ID once across certificate
actions. Headers, authentication cookies, file attributes, individual list
elements, browser-only state and provider records are reviewed separately.

## Application endpoint and field trace

Paths in this table are relative to `/api/v1/`. **Verified protected** means
the reviewed query uses ORM-bound values and application-owned query structure.
The test section identifies where that conclusion was also checked at runtime.

| Path and method | Accepted input and database handling | Status |
| --- | --- | --- |
| `POST auth/register/` | `full_name`, `email`, `password`, `confirm_password`. Validates fields and email, performs fixed username/email ORM lookups and stores a password hash through Django. [Serializer](../../backend/apps/accounts/serializers.py#L25) | Verified protected |
| `POST auth/login/` | `email`, `password`. CSRF precedes fixed email/username lookups and Django password verification. [Serializer](../../backend/apps/accounts/serializers.py#L80) | Verified protected |
| `POST auth/forgot-password/` | `email`. Validated, normalized and used as a value in a fixed `email__iexact` lookup. The public result is generic. [Recovery service](../../backend/apps/accounts/password_recovery.py#L40) | Verified protected |
| `POST auth/reset-password/` | `uid`, `token`, `password`, `confirm_password`. The decoded UID is validated before the ORM identity lookup. Token and password validation gate the password and blacklist writes. [Serializer](../../backend/apps/accounts/serializers.py#L120) · [Recovery service](../../backend/apps/accounts/password_recovery.py#L87) | Verified protected |
| `POST auth/token/refresh/`, `POST auth/logout/`, `GET auth/me/` | The refresh cookie and Bearer header follow JWT verification and ORM user/token lookups. The refresh and logout requests use CSRF. No request-body database selectors. [Views](../../backend/apps/accounts/views.py#L115) · [Logout and current user](../../backend/apps/accounts/views.py#L183) | Verified protected |
| `GET auth/csrf/`, `GET onboarding/options/`, `GET health/` | No application query selectors. The handlers generate the CSRF material, return fixed onboarding choices, or return liveness. Options still resolves an authenticated principal. [Auth views](../../backend/apps/accounts/views.py#L108) · [Options](../../backend/apps/onboarding/views.py#L15) · [Health](../../backend/api/views.py#L11) | Not applicable to SQL injection for the handler inputs |
| `GET/POST/PATCH onboarding/profile/` | 15 writable fields: `current_status`, `qualification`, `specialization`, `college`, `work_experience`, `career_domain`, `target_job_role`, `career_objective`, `preparation_duration`, `programming_languages`, `technical_skills`, `tools_and_technologies`, `has_previous_projects`, `projects`, `certifications`. The first two knowledge arrays each accept `name` and `proficiency`. Projects accept `title`, `description`, and `technologies_used`. The serializer controls field names, lengths and choices. Writes scope profile and related rows to the JWT principal. [Serializer](../../backend/apps/onboarding/serializers.py#L68) · [Views](../../backend/apps/onboarding/views.py#L35) | Verified protected |
| `GET/POST/DELETE onboarding/resume/`, `GET onboarding/resume/download/`, `GET/POST onboarding/certificates/`, `DELETE onboarding/certificates/<certificate_id>/`, `GET onboarding/certificates/<certificate_id>/download/` | Multipart `file` or `files`; filename, declared MIME type and bytes are untrusted. The validator limits size, cleans the name, and detects type from content. File bytes go to S3 and Django stores metadata as ORM values. The certificate UUID is bound alongside the authenticated owner. [Upload validation](../../backend/apps/onboarding/documents.py#L84) · [Document views](../../backend/apps/onboarding/document_views.py#L73) | Verified protected for Django metadata and selectors |
| `GET jobs/`, `GET jobs/recommendations/` | `title`, `company`, `location`, `employment_type`, `work_mode`, `experience_level`, `availability`, `skill`, `freshness`, `salary_min`, `salary_max`, `currency`, `salary_period`, `posted_since`, and `page`. The serializer defines accepted types and ranges. Fixed field sets and fixed lookup operators build ORM filters. Sort order is application-owned and the DRF page size is 20. [Filters](../../backend/apps/job_opportunities/serializers.py#L7) · [Query construction](../../backend/apps/job_opportunities/views.py#L24) | Verified protected |
| `POST jobs/search/`, `GET jobs/search/<request_id>/`, `GET jobs/<job_id>/` | Search takes an empty object. Collection uses the authenticated profile and the no-collection response reuses the fixed job filters. Both IDs are UUIDs. Status is scoped to the subscriber and detail to the eligible job set. [Job endpoints](../../backend/apps/job_opportunities/views.py#L95) | Verified protected |
| `GET resources/videos/`, `GET resources/courses/`, `GET resources/recommendations/` | `difficulty`, `pricing`, `platform`, `resource_type`, `skill` and `page`. Fixed choices and bounded skill text filter serialized records in Python. Database retrieval uses fixed lookups for the authenticated profile and its stored role. [Recommendation view](../../backend/apps/learning_resources/views.py#L89) | Verified protected |
| `POST resources/search/`, `GET resources/search/<request_id>/` | Search takes an empty object and builds a plan from the authenticated profile. If it returns recommendations, it runs the same filter logic. The status UUID and authenticated subscriber are ORM values. [Search endpoints](../../backend/apps/learning_resources/views.py#L133) | Verified protected |

## Other trust boundaries

| Surface | Evidence | Status |
| --- | --- | --- |
| Shared headers and cookies | Authorization and refresh credentials are parsed before identity lookups. CSRF, origin, referer, and the backend origin header are checked as request metadata. Proxy metadata and client identity used by throttles do not construct queries. [Settings](../../backend/config/settings/base.py#L172) · [Origin middleware](../../backend/common/origin_protection.py#L24) | Verified protected where identity reaches the ORM. Not applicable to SQL injection for metadata-only checks. |
| Job provider data | External IDs, URLs, titles, descriptions, company, location, job classifications, skill labels, dates, salary, and bounded nested metadata are normalized. Fixed dictionaries define fields and JSON keys. Identity hashes, records, and values reused during later search remain data. [Normalization](../../backend/apps/job_opportunities/normalization.py#L141) · [Persistence](../../backend/apps/job_opportunities/collection.py#L88) | Verified protected |
| Learning-resource provider data | Search records contribute titles, descriptions, approved platform URLs and external IDs, channel and course metadata, and bounded raw fields. Fixed normalization and ORM persistence handle these values, including later reads from stored snapshots. [Normalization](../../backend/apps/learning_resources/normalization.py#L85) · [Persistence](../../backend/apps/learning_resources/collection.py#L320) | Verified protected |
| Operator commands and migrations | The job and learning refresh commands take positive user IDs and role or domain selectors. The shell inputs are typed or checked and forwarded to fixed ORM lookups. The learning data migration uses historical ORM models and fixed fields. [Job command](../../backend/apps/job_opportunities/management/commands/refresh_job_opportunities.py#L15) · [Learning command](../../backend/apps/learning_resources/management/commands/refresh_learning_resources.py#L17) · [Data migration](../../backend/apps/learning_resources/migrations/0002_shared_resources_and_search.py) | Verified protected |
| Django admin | Production registers Django Users and Groups and SimpleJWT Outstanding and Blacklisted Tokens. Inspected configuration uses fixed model search fields, list filters and default ordering. Admin uses framework login, model forms, object identifiers, lookup and ordering handling, and permission gates. [Admin mount](../../backend/config/urls.py#L24) | Unable to verify end-to-end. Admin CRUD, autocomplete and framework-internal query execution were outside the runtime suite. |
| Frontend preview flows | The onboarding form, profile edits, assessment filters and answers, development jobs and learning filters, and dashboard preview do not wire those inputs to a database-backed API in this revision. Review includes custom education, institution and role values, skills, career and learning preferences, search and sort controls, saved selections, and the development preview-state query parameter. Backend jobs, learning and onboarding APIs were exercised directly. [Onboarding form](../../frontend/src/hooks/useOnboardingForm.js) · [Jobs filters](../../frontend/src/hooks/useJobFilters.js) · [Learning filters](../../frontend/src/hooks/useLearningFilters.js) · [Assessments](../../frontend/src/pages/Assessments.jsx) | Not applicable to SQL injection for preview-only controls |
| Assessment, career roadmap and AI persistence | No mounted assessment, roadmap or Gemini API or implemented database write path for generated questions, answers, roadmaps, prompts, or model output was present in the inspected revision. [Mounted routes](../../backend/config/urls.py#L23) | Not applicable to SQL injection in this revision |
| External ATS | The browser sends multipart `file` to `/ats-api/import-cv` and `/ats-api/score-cv` and reads `/ats-api/health`. Parsed fields and scores are consumed in the browser. Django has no path that persists ATS extracted content. The upstream application and its database are outside the repository. [Browser client](../../frontend/src/api/resumeApi.js) · [Vercel route](../../frontend/vercel.json#L5) | Unable to verify upstream SQL handling |

## Findings and verification

- **Confirmed SQL injection findings: 0.** Source review found no application-owned
  raw SQL execution sites, custom SQL expression templates, or user-selected
  database identifiers. Interpolation in the jobs view constructs ORM lookup
  names from fixed field and operator choices. Django still binds their values.
  [Django query parameterization](https://docs.djangoproject.com/en/5.2/topics/security/#sql-injection-protection) · [OWASP SQL injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)
- **Database errors:** the multipart test injects a synthetic database exception
  with debug off. The response is a generic HTTP 500, the prior document is
  retained, and the replacement object is removed. Production sets debug off
  and its console formatter omits free-form database exception messages.
  [Production settings](../../backend/config/settings/production.py) · [Formatter](../../backend/config/settings/base.py#L324)
- **Regression evidence:** the auth test checks query parameters, verifies that
  a quoted identity still requires the correct password and checks that no
  other account is created. The jobs test persists a provider record, reads it,
  and reuses the text through the search API. It compares statement templates,
  checks bound values, tests invalid filtering and page values, and verifies
  that unsupported ordering leaves the results in their original order.
  Profile and multipart tests verify punctuation, nested JSON, ownership and
  rollback. The learning fixture carries nested provider text through collection
  and persisted snapshots. The test files were removed after the recorded run.
- **Results:** 126 Django tests passed on disposable loopback PostgreSQL. System
  checks passed for the test configuration and synthetic production settings.
  A dry-run migration drift check found no changes. Installed backend package
  versions matched all manifest pins and `pip check` found no broken
  requirements. No application frontend files changed.
- **Scope limits:** checks exercise query/value separation and ordinary edge
  cases rather than executing injection payloads. No live Neon, production
  administration, or external ATS testing was performed. Database roles,
  server-side procedures and deployed dependency versions therefore remain
  outside the evidence. Dependency compatibility is separate from a CVE scan.

There is no runtime change or database migration to deploy for this audit.
Use the [SQL injection review standard](../../security.md#sql-injection-review-for-new-inputs-and-queries)
when reviewing future inputs and queries.
