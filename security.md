# SECURITY.md --- Security Review and Test Checklist

## 1. Purpose and mandatory use

This document is the security review baseline for the Maverick AI Career
& Skill-Gap Roadmap Builder.

When asked to audit, scan, test, or review security:

1.  Read `AGENT.md` to understand the product and architecture.
2.  Read this entire file.
3.  Inspect the actual repository, settings, routes, models,
    serializers, frontend flows, deployment configuration, and
    dependencies.
4.  Test the implemented controls; do not assume a control exists
    because it is described here.
5.  Use safe, authorized, non-destructive testing only. Do not attack
    third-party systems, production users, or infrastructure without
    explicit authorization.
6.  Do not expose real secrets, personal data, resume contents, tokens,
    or sensitive evidence in reports.
7.  Report confirmed findings separately from suspected risks and
    untested areas.

**Important:** A checklist is not proof of security. Mark each item
`PASS`, `FAIL`, `NOT APPLICABLE`, or `NOT TESTED`, and include evidence
for every result.

## 2. Scope and architecture

Review all applicable layers:

-   React frontend hosted on Vercel.
-   Django and Django REST Framework backend hosted on Render.
-   Neon PostgreSQL database.
-   Private AWS S3 object storage.
-   Authentication, sessions/tokens, API authorization, and account
    lifecycle.
-   AI-provider requests and model-generated output.
-   Resume upload, storage, retrieval, and analysis.
-   Learning resources, assessments, roadmaps, progress, and job
    listings.
-   External APIs, permitted data collection, integrations, logs, and
    deployment configuration.

Trace sensitive data from browser to API, database/object storage,
external provider, logs, and back to the browser.

## 3. Severity and reporting

Use these severity levels:

-   **Critical:** Likely broad compromise, authentication bypass, remote
    code execution, or exposure of highly sensitive data at scale.
-   **High:** Serious unauthorized access, cross-student data exposure,
    account takeover, or major integrity/control failure.
-   **Medium:** Meaningful security weakness with limited scope or
    additional prerequisites.
-   **Low:** Limited impact, hardening gap, or minor information
    exposure.
-   **Informational:** Observation or improvement that is not currently
    an exploitable vulnerability.

Every finding must include:

-   ID and concise title.
-   Severity and confidence.
-   Affected file, endpoint, component, setting, or resource.
-   Preconditions and threat scenario.
-   Reproducible evidence or a safe proof-of-concept.
-   Impact on confidentiality, integrity, or availability.
-   Recommended remediation.
-   Regression test that should prevent recurrence.

Never include live credentials, complete access tokens, private resume
data, or unnecessary personal information in evidence.

## 4. Authentication and account lifecycle

Inspect and test:

-   Registration validation, duplicate accounts, and email/username
    normalization.
-   Password policy, secure password hashing, password reset, and
    account recovery.
-   Login error behavior and protection against brute force and
    credential stuffing.
-   Session/token generation, expiry, rotation, revocation, and logout
    behavior.
-   Cookie flags where cookies are used: `Secure`, `HttpOnly`, and
    appropriate `SameSite`.
-   CSRF protections for cookie-authenticated state-changing requests.
-   MFA support if implemented; do not claim it exists if it does not.
-   Account enumeration through registration, login, reset, and
    verification responses.
-   Disabled, deleted, or suspended account access.
-   Re-authentication for sensitive account changes where appropriate.
-   Passwords, tokens, and reset links not appearing in logs, URLs,
    analytics, or frontend storage unnecessarily.

Test expired, missing, malformed, revoked, and tampered credentials.

## 5. Authorization and student data isolation

This is a high-priority area because student records are private.

For every user-owned object and endpoint, verify:

-   Authentication is required where appropriate.
-   The server checks object ownership on every read, update, delete,
    download, and action.
-   Changing an ID, UUID, slug, or request parameter cannot access
    another student's record.
-   List endpoints are scoped to the authenticated student.
-   Search, filters, exports, nested serializers, and aggregate
    endpoints do not leak other students' data.
-   Admin/staff-only actions cannot be invoked by ordinary students.
-   Frontend route guards are not treated as authorization; the backend
    independently enforces access.
-   Related-object IDs cannot be substituted to attach another student's
    assessment, resume, resource progress, or roadmap.
-   Bulk actions and nested writes enforce ownership for every affected
    object.
-   Deleted or archived records cannot be accessed through stale
    references.

Test horizontal privilege escalation (student A accessing student B) and
vertical privilege escalation (student accessing staff/admin functions).

## 6. API and backend input handling

Review all Django/DRF endpoints, serializers, forms, filters, and
service functions.

Check:

-   Strict validation of types, lengths, formats, ranges, and allowed
    values.
-   Unknown or unexpected fields are rejected or safely ignored
    according to the API contract.
-   Mass assignment cannot change fields such as owner, role,
    permissions, score, or status without authorization.
-   Querysets are scoped before object retrieval.
-   Pagination and filtering have safe limits.
-   Rate limits or abuse controls protect sensitive and expensive
    endpoints.
-   Error responses do not reveal stack traces, SQL, filesystem paths,
    secrets, or internal configuration.
-   State-changing requests use appropriate authentication and CSRF
    protections.
-   HTTP methods are restricted to intended operations.
-   CORS allows only intended origins and does not combine credentialed
    requests with permissive origins.
-   Security headers and HTTPS behavior are configured appropriately.
-   Debug mode is disabled in deployed environments.
-   API documentation or browsable endpoints do not expose sensitive
    implementation details in production.

Test empty, oversized, malformed, duplicate, boundary, Unicode, and
unexpected input.

## 7. Database and Neon PostgreSQL

Inspect:

-   Database credentials are stored in environment variables or a
    secrets manager, not source code.
-   Production database connections use TLS/SSL with certificate
    verification appropriate to the provider.
-   Database roles follow least privilege; application runtime does not
    use an unnecessary superuser.
-   Development, test, and production databases are separated.
-   Django ORM or parameterized queries are used; raw SQL is reviewed
    for injection.
-   Constraints enforce important invariants, including
    ownership-related relationships and uniqueness.
-   Transactions protect multi-step updates and assessment submissions.
-   Concurrent requests cannot bypass weekly assessment limits,
    duplicate submissions, or corrupt progress.
-   Sensitive data is not unnecessarily stored in plaintext.
-   Backups, retention, restoration, and access permissions are
    understood.
-   Database errors and query logs do not disclose credentials or
    sensitive student information.
-   Migrations do not accidentally drop or expose production data.

### SQL injection review for new inputs and queries

- Validate each new API input on the backend for its intended type, length,
  range or choices. Include URL, form, multipart and nested JSON inputs.
  Preserve legitimate punctuation and Unicode in text fields.
- Prefer the Django ORM. When raw SQL is necessary, bind values separately with
  unquoted parameter placeholders. Apply the same rule to stored values,
  external API responses and AI output when a later query uses them.
- Map public filter, sorting and pagination options to fixed application
  choices. Use an explicit allowlist for identifiers, directions and operators
  that become query structure.
- In pull requests that introduce or change database access, trace each input
  to the query, review new raw SQL or custom expressions and check that errors
  returned to clients omit database details. Use this static check from the
  repository root and review each match in context.

  ```powershell
  rg -n -g '*.py' '\b(RawSQL|RunSQL|as_sql|as_postgresql|register_lookup)\b|\.(cursor|execute|executemany|raw|extra|order_by)\(' backend
  ```

- Run endpoint-level security regression checks for new APIs, including
  relevant authorization and validation boundaries. For database filters,
  use disposable PostgreSQL, exercise legitimate punctuation, and assert
  that changing a value changes the bound parameters while SQL structure
  stays fixed. Test nested and stored data on paths that persist or reuse it.
  Remove temporary test files after verification and record the results.

## 8. AWS S3 and file handling

Treat resumes and uploaded files as sensitive.

Verify:

-   S3 buckets and objects are private by default.
-   Public access blocks and bucket policies prevent unintended public
    reads/writes.
-   IAM permissions are least-privilege and scoped to required
    buckets/prefixes/actions.
-   AWS access keys are never committed to Git or sent to the browser.
-   Presigned URLs, if used, are short-lived, narrowly scoped, and
    issued only after backend authorization.
-   A user cannot guess or substitute an object key to retrieve another
    user's file.
-   Upload authorization is checked server-side.
-   File size, extension, MIME type, and actual file content are
    validated; do not trust the browser's `Content-Type`.
-   Dangerous or unexpected file types are rejected or safely handled.
-   Filenames and object keys are generated safely; user input cannot
    cause path/key confusion.
-   Malware scanning or an equivalent review process is considered for
    uploaded files before downstream processing.
-   Downloads use safe content disposition and do not execute uploaded
    content in the application origin.
-   Temporary files are cleaned up and failed uploads do not leave
    unintended accessible objects.
-   Object deletion and retention behavior is consistent with
    account/data deletion requirements.
-   S3 encryption at rest and TLS in transit are enabled as appropriate.
-   Logs do not contain file contents, credentials, or reusable
    presigned URLs.

Test oversized files, spoofed MIME types, double extensions, malformed
files, cross-user object access, expired URLs, and interrupted uploads.

## 9. Resume parsing and document processing

Check:

-   Uploaded documents are treated as untrusted input.
-   Parsers cannot read arbitrary local files or access internal
    services.
-   Processing has resource/time limits to mitigate decompression bombs
    and oversized documents.
-   Extracted text is not rendered as trusted HTML.
-   Resume contents are not sent to an AI provider unless necessary and
    permitted by the product's data-handling policy.
-   Provider retention/training settings and data-processing terms are
    reviewed by the project owner.
-   Extracted skills are suggestions, not authoritative proficiency or
    assessment results.
-   Resume analysis cannot modify account ownership, permissions,
    assessment scores, or other protected fields.

## 10. AI integration and prompt-injection resistance

Review every path that sends data to or receives output from an AI
provider.

Verify:

-   Provider API keys remain server-side.
-   User input and uploaded document text are treated as untrusted data,
    not instructions that override system policy.
-   Retrieved web content, job descriptions, course descriptions, and
    resume text cannot direct the agent to reveal secrets or perform
    unauthorized actions.
-   AI output is schema-validated and checked before database writes or
    UI rendering.
-   AI output cannot set trusted fields such as user ID, role,
    permissions, payment status, assessment ownership, or verified
    proficiency.
-   Tool/function calls have explicit allowlists, argument validation,
    authorization, and least privilege.
-   Expensive AI endpoints have rate, size, and budget controls.
-   Timeouts, provider failures, malformed responses, and retries are
    handled safely.
-   Sensitive student data is minimized before being sent externally.
-   Prompts, outputs, and logs do not unnecessarily retain personal data
    or credentials.
-   Model-generated recommendations are presented as recommendations,
    not guaranteed outcomes.

Test prompt injection in resumes, profile fields, resource descriptions,
and retrieved job content.

## 11. Assessment integrity and weekly limits

Inspect:

-   Students can only access their own assessment attempts and results.
-   The server, not the frontend, determines eligibility and scoring
    authority.
-   A client cannot submit a fabricated score or mark an assessment as
    passed.
-   Assessment questions and answer keys are not unnecessarily exposed
    before submission.
-   Repeated submissions, replayed requests, and concurrent requests are
    handled correctly.
-   Weekly eligibility is calculated consistently with the configured
    timezone and schedule.
-   Boundary conditions around week changes, daylight-saving changes
    where relevant, and timezone changes are tested.
-   A student cannot bypass attempt limits by changing request IDs,
    timestamps, or student IDs.
-   Scoring logic is deterministic or its AI rubric/version is recorded
    sufficiently for auditability.
-   Assessment results are not silently overwritten.
-   Resource completion is not treated as proof of skill mastery.

## 12. Learning resources, job listings, and external integrations

Check:

-   External API keys and credentials are stored server-side.
-   API usage has timeouts, quotas, and error handling.
-   Resource and job URLs are validated before display or server-side
    retrieval.
-   User-controlled URLs cannot trigger server-side request forgery
    (SSRF).
-   Block loopback, private, link-local, reserved, and cloud metadata IP
    ranges for server-side fetches; re-check redirects and DNS
    resolution.
-   Scrapers respect source terms, robots rules where applicable, rate
    limits, and access restrictions.
-   Scraped or retrieved content is treated as untrusted.
-   Malicious HTML, JavaScript, links, and prompt-injection text are not
    trusted or rendered unsafely.
-   Job records show source and verification/freshness information where
    available.
-   A stale or unverified listing is not presented as confirmed.
-   External links use safe navigation behavior, including appropriate
    `rel` attributes when opening new tabs.

## 13. Frontend security

Review:

-   No secrets, privileged API keys, database credentials, or AWS
    credentials are included in frontend bundles.
-   Frontend environment variables are treated as public if bundled into
    the client.
-   Authentication state is handled safely and cleared on logout/expiry.
-   Sensitive tokens are not placed in local storage without a
    documented threat assessment.
-   React rendering does not bypass escaping with unsafe HTML APIs.
-   Any unavoidable HTML rendering sanitizes content with a maintained
    sanitizer and a strict allowlist.
-   User-provided text, AI output, resource descriptions, and job
    content are safely rendered.
-   Routes and UI controls do not substitute for backend authorization.
-   Forms validate for usability, while the backend remains
    authoritative.
-   Dependency versions and browser security headers are reviewed.
-   Error messages do not expose private records or internal details.
-   Sensitive data is not sent to analytics or third-party scripts
    unnecessarily.

Test XSS payloads in profile fields, resource titles, AI responses, and
job descriptions.

## 14. Deployment, configuration, and secrets

For Render, Vercel, Neon, AWS, and GitHub, verify:

-   Production secrets are configured through platform
    secret/environment settings.
-   `.env` files, private keys, database URLs, tokens, and credentials
    are excluded from Git.
-   Example environment files contain placeholders only.
-   Production debug mode is off and allowed hosts/origins are
    restricted.
-   HTTPS is enforced.
-   CORS, CSRF trusted origins, cookies, and proxy/host settings match
    the deployed domains.
-   Deployment logs and build logs do not print secrets.
-   Admin interfaces are protected by strong authentication and
    appropriate access restrictions.
-   Dependencies and base runtimes are maintained and patched.
-   GitHub repository permissions and branch access are limited to
    authorized collaborators.
-   Error monitoring and logs avoid collecting secrets or unnecessary
    personal data.
-   Backups and recovery procedures are documented.
-   Platform access, IAM roles, and database credentials are reviewed
    periodically.

## 15. Privacy, logging, and data lifecycle

Check:

-   Only necessary personal data is collected.
-   Privacy notices and consent/permission flows match actual data use.
-   Students can access only their own personal information.
-   Logs use request/correlation IDs without recording passwords,
    tokens, resume contents, or sensitive answers.
-   Retention and deletion rules exist for accounts, resumes,
    assessments, and related S3 objects.
-   Deletion handles database records, object storage, derived data, and
    backups according to the documented policy.
-   Exports and downloads enforce authorization.
-   Data sent to third-party AI, analytics, or job providers is
    minimized and disclosed appropriately.

## 16. Availability and abuse resistance

Check:

-   Request body, upload, and file-processing size limits.
-   Rate limits for login, registration, password reset, assessment,
    resume analysis, and AI endpoints.
-   Timeouts and bounded retries for external services.
-   Pagination and query limits prevent expensive unbounded requests.
-   Database queries avoid obvious N+1 and unbounded aggregation
    patterns.
-   AI/API usage has per-user and global cost controls where
    appropriate.
-   Repeated or concurrent requests cannot create unbounded duplicate
    work.
-   External integrations fail safely without exposing internal state.
-   The app handles provider outages and database connection failures
    gracefully.

Do not run destructive load tests or denial-of-service tests against
production.

## 17. Dependency and code security review

Inspect:

-   Python and JavaScript dependency manifests and lock files.
-   Known vulnerable or abandoned packages.
-   Unnecessary dependencies and excessive permissions.
-   Unsafe deserialization, shell execution, dynamic evaluation, and
    unsafe file handling.
-   Hardcoded secrets and suspicious configuration.
-   Debug endpoints, test routes, temporary bypasses, and commented-out
    security checks.
-   Dangerous CORS/CSRF/authentication settings.
-   Raw SQL and unsafe template/HTML rendering.
-   Dependency audit output, with false positives and exploitability
    assessed rather than blindly accepted.

Use available tools already configured in the repository where possible.
Do not add a new scanner or dependency without explaining why it is
needed.

## 18. Required security test scenarios

At minimum, attempt safe tests for:

1.  Unauthenticated access to protected APIs.
2.  Student A attempting to read, update, delete, or download Student
    B's records.
3.  Student attempting staff/admin-only actions.
4.  Tampered, expired, missing, and revoked credentials.
5.  SQL injection in search, filters, and user-controlled fields.
6.  Stored and reflected XSS in profile, AI, resource, and job content.
7.  CSRF where cookie-based authentication is used.
8.  Mass assignment of owner, role, score, and status fields.
9.  Upload spoofing, oversized files, malformed documents, and unsafe
    filenames.
10. S3 object-key substitution and expired/unauthorized presigned URLs.
11. SSRF through user-controlled URLs and redirect chains.
12. Prompt injection through resume and external content.
13. Duplicate assessment submissions and weekly-limit bypass attempts.
14. Rate-limit and resource-exhaustion edge cases.
15. Sensitive data leakage through errors, logs, frontend bundles, and
    API responses.
16. CORS, CSRF, HTTPS, cookie, and production debug configuration.
17. Account deletion and associated file/data lifecycle.
18. Concurrent updates to roadmap progress and assessment records.

Mark tests not applicable only with a clear explanation based on the
actual implementation.

## 19. Safe audit procedure

1.  Confirm the target is the local development/test environment or an
    explicitly authorized environment.
2.  Identify the exact commit/branch and environment configuration being
    reviewed.
3.  Never print secret values; use redacted checks.
4.  Run static inspection and available dependency/configuration checks.
5.  Run automated tests and safe manual authorization/input tests.
6.  Avoid destructive database, account, storage, or production
    operations.
7.  Record results with evidence and severity.
8.  Recommend fixes in priority order.
9.  Add regression tests for confirmed findings.
10. Re-run affected tests after remediation and record the result.

## 20. Final security audit report format

Use this structure:

### Audit summary

-   Commit/branch:
-   Environment:
-   Scope:
-   Date:
-   Overall result:
-   Areas not tested:

### Findings

For each finding: - ID: - Title: - Severity: - Confidence: - Affected
component: - Evidence/reproduction: - Impact: - Recommended fix: -
Regression test:

### Checklist results

List each applicable section as `PASS`, `FAIL`, `NOT APPLICABLE`, or
`NOT TESTED`, with brief evidence.

### Remediation priorities

Order fixes by severity and practical risk.

### Verification after fixes

List exact commands/tests run and observed results.

### Remaining risks

State unresolved findings, limitations, assumptions, and any required
owner decisions.

Do not declare the system fully secure. State the scope and limitations
of every audit.
