# Application security checklist

Use this register alongside the [threat model](THREAT_MODEL.md), [review skill](../../skills/security-review.md), and [security policy](../../SECURITY.md).

Statuses are `NOT_STARTED`, `PLANNED`, `IMPLEMENTED`, `VERIFIED`, `FAILED`, and `NOT_APPLICABLE`. Planning records intent. Implementation requires a code or configuration reference. Verification requires a reproducible result with environment, date, and evidence. Record rationale for any applicability exception.

| Control ID | Requirement | Component | Proposed implementation | Priority | Verification method | Current status | Testing evidence |
|---|---|---|---|---|---|---|---|
| SEC-001 | Secure user authentication | Django | Use vetted Django authentication and enforce authentication on private endpoints | High | Test valid, invalid and anonymous access | PLANNED | Pending |
| SEC-002 | Password hashing and salting (Argon2id or PBKDF2) | Django | Use Django Argon2id or PBKDF2 hashers with per-password salts | High | Inspect configured hashers and stored test hashes | PLANNED | Pending |
| SEC-003 | Strong password validation | Django | Enable minimum length, common-password and similarity validators | High | Run password policy tests at registration and reset | PLANNED | Pending |
| SEC-004 | Multi-factor authentication (MFA), especially for administrators | Django/admin | Require a second factor for privileged accounts and plan user enrollment | High | Test enrollment, challenge and recovery | PLANNED | Pending |
| SEC-005 | Role-based access control (RBAC) | Django | Map roles to explicit permissions and deny access by default | High | Run a route-by-role permissions matrix | PLANNED | Pending |
| SEC-006 | Backend-level authorization | DRF | Apply permission classes before reading or mutating data | High | Test direct requests across roles | PLANNED | Pending |
| SEC-007 | Object-level access control | DRF | Scope querysets to the requesting principal and check object permissions | High | Test cross-account list, read, update and delete | PLANNED | Pending |
| SEC-008 | JWT or secure session management | Django | Use server-managed sessions with secure cookies or approve an equivalent JWT design | High | Inspect configuration and test session lifecycle | PLANNED | Pending |
| SEC-009 | Access token expiration | Django | Apply bounded credential and session expiry | High | Test expired access against protected endpoints | PLANNED | Pending |
| SEC-010 | Refresh token rotation and revocation | Django | Rotate refresh tokens and revoke reuse if JWT is adopted. For sessions document applicability | High | Test rotation, reuse and revocation or record an evidenced applicability decision | PLANNED | Pending |
| SEC-011 | Secure logout functionality | Django | Invalidate server-side sessions or revoke applicable tokens | High | Replay a signed-out test session and expect rejection | PLANNED | Pending |
| SEC-012 | Secure password reset and account recovery | Django | Use short-lived single-use reset links and uniform responses | High | Test expired, reused and unknown-account cases | PLANNED | Pending |
| SEC-013 | Brute-force attack prevention | Django/edge | Limit authentication attempts per identity and source | High | Verify throttling with bounded repeated invalid attempts | PLANNED | Pending |
| SEC-014 | API rate limiting and throttling | DRF/edge | Use global and per-user limits with stricter AI and upload quotas | High | Test threshold, reset and HTTP 429 | PLANNED | Pending |
| SEC-015 | HTTPS and TLS encryption | Edge/integrations | Enforce HTTPS and verify upstream certificates | High | Inspect deployment and TLS configuration | PLANNED | Pending |
| SEC-016 | Sensitive data encryption at rest | PostgreSQL/S3 | Encrypt storage and backups with restricted key access | High | Inspect service and backup encryption settings | PLANNED | Pending |
| SEC-017 | SQL injection prevention | Django/PostgreSQL | Use ORM queries and bind raw query parameters | High | Review query call sites and run validation regression tests | PLANNED | Pending |
| SEC-018 | Cross-site scripting (XSS) prevention | React/Django | Render user and AI content as text and validate link schemes | High | Verify untrusted markup stays inert in browser tests | PLANNED | Pending |
| SEC-019 | Cross-site request forgery (CSRF) protection | Django | Require valid CSRF tokens for cookie-authenticated writes | High | Test missing and invalid tokens on unsafe methods | PLANNED | Pending |
| SEC-020 | Insecure direct object reference (IDOR) prevention | DRF/S3 | Require ownership checks on object references and downloads | High | Test cross-user access with seeded fixtures | PLANNED | Pending |
| SEC-021 | Server-side request forgery (SSRF) prevention | Django/egress | Use fixed service endpoints and reject arbitrary user-controlled destinations | High | Test destination policy with mocked network calls | PLANNED | Pending |
| SEC-022 | Privilege escalation prevention | DRF/admin | Restrict role changes and exclude privileged fields from public serializers | High | Test forbidden role changes and mass assignment | PLANNED | Pending |
| SEC-023 | Input validation and sanitization | React/DRF | Apply client constraints and authoritative server schemas with size limits | High | Test malformed, oversized and boundary inputs | PLANNED | Pending |
| SEC-024 | Secure API response filtering | DRF | Allowlist response fields and avoid private model data exposure | High | Assert response schemas and field visibility | PLANNED | Pending |
| SEC-025 | Secure HTTP headers | Edge/Django | Set HSTS, frame restrictions, nosniff and referrer policy | High | Inspect actual production response headers | PLANNED | Pending |
| SEC-026 | Content Security Policy (CSP) | Edge | Deploy a restrictive CSP with explicit allowances | High | Inspect headers and run browser compatibility checks | PLANNED | Pending |
| SEC-027 | CORS configuration | Django/edge | Allowlist approved frontend origins and required methods | High | Test preflight from allowed and unapproved origins | PLANNED | Pending |
| SEC-028 | Secure cookie and token storage | Browser/Django | Use Secure, HttpOnly and appropriate SameSite flags for sessions | High | Inspect Set-Cookie and browser storage | PLANNED | Pending |
| SEC-029 | Secure frontend caching | React/edge | Use no-store for sensitive responses and clear private query caches on logout | High | Inspect headers and verify account switching | PLANNED | Pending |
| SEC-030 | Secure file upload and download | Django/S3 | Validate size, type and signature, quarantine uploads and authorize downloads | High | Test rejected fixtures and cross-account download denial | PLANNED | Pending |
| SEC-031 | API key and secret management | Django/cloud | Use a secret manager or injected runtime environment and rotate credentials | High | Inspect configuration and scan source and history | PLANNED | Pending |
| SEC-032 | Environment variable protection | Deploy/React | Restrict runtime access and permit only public build-time values in VITE variables | High | Inspect bundles and deployment access permissions | PLANNED | Pending |
| SEC-033 | Database access restrictions | PostgreSQL/network | Use private connectivity and restrict ingress to approved clients | Medium | Verify network rules and denied connections | PLANNED | Pending |
| SEC-034 | Database least-privilege permissions | PostgreSQL | Separate runtime and migration roles and scope grants | Medium | Inspect grants and test denied administrative actions | PLANNED | Pending |
| SEC-035 | Database backup and recovery | PostgreSQL | Encrypt backups and rehearse restoration with recovery objectives | Medium | Record a successful timed restore and data checks | PLANNED | Pending |
| SEC-036 | Sensitive information leakage prevention | DRF/React/logging | Redact secrets and personal data from APIs, telemetry and builds | High | Inspect responses, bundles and representative logs | PLANNED | Pending |
| SEC-037 | Secure error and exception handling | Django/React | Return stable public messages and record sanitized diagnostic context | High | Simulate failures and inspect public and private output | PLANNED | Pending |
| SEC-038 | Dependency vulnerability scanning | GitHub/npm/Python | Enable Dependabot and audit locked dependencies before release | High | Record audit reports and remediation disposition | PLANNED | Pending |
| SEC-039 | Source code security scanning | GitHub/CI | Scan application source and triage findings | Medium | Record scanner configuration and reviewed results | PLANNED | Pending |
| SEC-040 | Git repository secret protection | GitHub | Enable Secret Scanning and push protection and review history | High | Confirm feature settings and record approved scanner evidence | PLANNED | Pending |
| SEC-041 | Server and infrastructure security | Cloud | Restrict IAM, ingress and egress and patch the platform | High | Review configuration and patch records | PLANNED | Pending |
| SEC-042 | Production configuration security | Django/edge | Disable debug, set allowed hosts and validate production settings | High | Run Django deployment checks and inspect deployment | PLANNED | Pending |
| SEC-043 | DDoS protection | Edge | Use platform mitigation, quotas and bounded resource consumption | High | Verify platform controls and approved load test evidence | PLANNED | Pending |
| SEC-044 | Security logging and monitoring | Django/ops | Capture sanitized security events and alert on important failures | Medium | Trigger a synthetic event and verify alert delivery | PLANNED | Pending |
| SEC-045 | Administrative activity audit logs | Django/admin | Record actor, action, target and timestamp for privileged changes | Medium | Perform a test action and verify the protected audit record | PLANNED | Pending |
| SEC-046 | Suspicious activity detection | Ops | Alert on unusual login failures, permission denials and usage spikes | High | Verify detection with synthetic events | PLANNED | Pending |
| SEC-047 | Third-party service and integration security | Gemini/S3 | Restrict service identities, pin approved endpoints and bound requests | High | Review grants and simulate timeout and provider failure | PLANNED | Pending |
| SEC-048 | User data privacy and protection | Django/Gemini/S3 | Minimize personal data and redact resume content before AI submission where feasible | Medium | Trace fields and verify private data access and disclosure | PLANNED | Pending |
| SEC-049 | Data retention and deletion policies | Django/PostgreSQL/S3 | Define retention and deletion across storage and backups | High | Test expiry and deletion and document backup limits | PLANNED | Pending |
| SEC-050 | Vulnerability assessment and penetration testing | Application | Scope and authorize defensive testing and track remediation | High | Review assessment and retest records | PLANNED | Pending |
| SEC-051 | Security incident response and recovery | Ops | Maintain triage, containment, credential rotation and recovery procedures | High | Run a tabletop exercise and track follow-ups | PLANNED | Pending |
| SEC-052 | OWASP Top 10 security verification | Application | Map applicable categories to controls and evidence | High | Review mapping and evidence coverage | PLANNED | Pending |
| SEC-053 | OWASP API Security Top 10 verification | DRF | Map applicable API categories to endpoint defenses | Medium | Review mapping and endpoint verification records | PLANNED | Pending |
| SEC-054 | OWASP ASVS-based security verification | Application | Select applicable ASVS requirements and map controls and tests | Medium | Record scope, selected version and evidence review | PLANNED | Pending |
| SEC-055 | Regular security updates and patch management | GitHub/ops | Schedule dependency and platform reviews and assign remediation owners | High | Review dated patch records and remaining findings | PLANNED | Pending |

Release requires zero unresolved Critical or High vulnerabilities. Review dependency audits, Dependabot, Secret Scanning and push protection. Keep credentials server-side. Verify client and server validation, AI rate and token limits, safe AI failure handling, HTTPS and restricted CORS.

## Local Django setup evidence

On 10 December 2026, using Django 5.2.20 on Windows, `manage.py check` reported zero issues and the local development page returned HTTP 200. The following observations cover the base configuration. Full control verification is pending.

- SEC-019. Confirmed `CsrfViewMiddleware` is enabled. Request-level CSRF tests are pending.
- SEC-031 and SEC-032. Confirmed that Django requires `DJANGO_SECRET_KEY` and rejects a missing, empty, or example value. Confirmed that the example file is trackable and the local environment file is ignored. Deployment secret controls are pending.
- SEC-042. Confirmed debug defaults to false, an explicit false is parsed correctly, and wildcard hosts are rejected. Production configuration checks are pending.

## Initial REST API evidence

On 10 December 2026, the Django system check and all six database-independent API tests passed. A loopback HTTP request with debug disabled returned HTTP 200 and the expected liveness JSON. Broader verification is pending.

- SEC-006. DRF defaults to authenticated access. Tests confirmed the liveness view allows anonymous access. Protected endpoint authorization tests are pending.
- SEC-014. Anonymous and authenticated throttle rates are configured. Threshold, concurrency, and production edge tests are pending.
- SEC-019 and SEC-023. Django CSRF middleware remains enabled with provisional DRF session authentication. The API defaults to JSON parsing. Authenticated write and endpoint validation tests are pending.
- SEC-024 and SEC-036. The liveness test asserts the exact two-field JSON response. Sensitive-field filtering for other endpoints is pending.
- SEC-027. Tests confirmed headers for both configured loopback origins, allowed preflight, omission of approval for an unlisted origin, and disabled cross-origin credentials. Production origins are pending.
- SEC-037. Tests confirmed HTTP 405 for unsupported methods. Exception handling and log redaction tests are pending.

## PostgreSQL preparation and security plan

- SEC-031, SEC-032, and SEC-036. Django loads the explicit backend environment file and gives process variables precedence. Git ignores local environment files and tracks the placeholder example. Keep database credentials out of frontend code, logs, and error output. Use separate environment credentials and rotate them after exposure and according to the deployment policy.
- SEC-015 and SEC-047. Require TLS for Neon connections. Prefer `sslmode=verify-full` with trusted CA and hostname verification. Connection and certificate verification are pending.
- SEC-016, SEC-033, and SEC-034. Verify encryption at rest and restrict database access to approved clients. Use separate development and production databases or branches and least-privilege roles. Give schema changes to a separate migration role. Verify permissions and network access before release.
- SEC-017. Use the Django ORM and bind parameters for any raw SQL. Review actual query code when it exists.
- SEC-035. Confirm encrypted backup retention and restricted restore access, document recovery steps and objectives, and rehearse restoring into an isolated environment.

The database controls retain their existing statuses. Access configuration and recovery tests are pending.

## PostgreSQL configuration evidence

- SEC-015 and SEC-047. On 10 December 2026, offline checks confirmed that the PostgreSQL configuration requires TLS, preserves stronger certificate verification modes, and rejects weaker modes. Django's read-only `SELECT 1` returned `1` on the approved pooled Neon development endpoint. Psycopg confirmed TLS on the client-to-pooler connection. `pg_stat_ssl` reported no TLS on the PostgreSQL backend session, so TLS across both legs remains unverified. Certificate hostname verification and direct-endpoint verification are pending.
- SEC-031, SEC-032, SEC-036, and SEC-037. Offline checks confirmed sanitized configuration errors for missing, placeholder, malformed, and non-PostgreSQL URLs. Git still ignores the local environment file. API tests passed with database access blocked.
- SEC-034. The development role owns the database, can create databases and roles, has `USAGE` and `CREATE` on `public`, and can bypass row-level security. It is not a superuser. Use a separate least-privilege runtime role before deployment. No permissions were changed.
- SEC-016, SEC-017, SEC-033, and SEC-035. Provider encryption at rest, application query review, access restrictions, backups, and recovery remain pending. The overall control statuses are unchanged.

## Settings profiles and application foundation evidence

- SEC-002 and SEC-003. The project retains Django's PBKDF2 hashing defaults and standard common-password, numeric-password, and similarity validators. The current password requirements for registration and recovery are documented in the [authentication guide](../../backend/AUTHENTICATION.md#password-requirements).
- SEC-015, SEC-025, SEC-027, SEC-028, and SEC-042. Offline production checks exercised HTTPS redirection, host rejection, nosniff, frame denial, referrer policy, and allowlisted CORS. Secure cookie flags are configured. Live cookie and proxy checks are pending. Django deploy check reported `security.W004` while HSTS is deferred until hosting is verified.
- SEC-019. Both profiles retain Django's CSRF middleware and explicit trusted-origins settings. Authenticated write tests remain pending.
- SEC-026. Plan separate React and Django admin policies and report-only validation. No CSP enforcement is configured.
- SEC-031, SEC-032, SEC-036, SEC-037, and SEC-044. Development loads the ignored local environment file with process precedence. Production uses injected settings, disables debug, and emits metadata-only console logs. A synthetic secret in a log message was omitted during verification. Hosting log controls, monitoring, and exception review are pending.
- SEC-045 and SEC-046. Administrative audit records and suspicious-activity detection are planned.

These observations record partial implementation and scoped verification. Overall control statuses are preserved.
