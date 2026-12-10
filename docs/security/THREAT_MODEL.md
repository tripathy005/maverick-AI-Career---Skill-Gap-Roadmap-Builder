# STRIDE threat model

This model describes the planned application. Track mitigation and evidence in the [security checklist](SECURITY_CHECKLIST.md).

## Assets and trust boundaries

- The browser submits credentials, profile details, skill assessments, progress updates and optional resumes to Django over HTTPS. Django owns identity, permissions and validation.
- Django persists users, profiles, assessments, roadmaps and progress in private PostgreSQL over a restricted connection. Administrative access crosses a separate privileged boundary.
- Django sends minimized inputs to Gemini through a server-side service identity. Gemini output crosses an external trust boundary and requires schema validation.
- Resumes cross the upload boundary into quarantine and then private S3 storage. Django checks ownership before issuing short-lived download access.
- The GitHub and package supply chain crosses the deployment boundary. Protect credentials, lock dependencies and review changes.

| STRIDE category | Project threats | Proposed mitigations |
|---|---|---|
| Spoofing | Credential stuffing, stolen sessions and administrator impersonation | Harden password hashing, apply rate limits and admin MFA, and expire and revoke sessions |
| Tampering | SQL injection, XSS, CSRF, malicious resumes, prompt injection and compromised dependencies | Use parameterized ORM queries, inert rendering, CSRF validation, upload quarantine, explicit AI schemas and locked dependencies |
| Repudiation | Denial of privileged changes or access to private records | Log actor, action, target and timestamp in protected audit records and redact sensitive values |
| Information disclosure | IDOR, SSRF, leaked credentials, resume exposure and sensitive error details | Scope every object lookup, fix outbound service destinations, keep S3 private, minimize AI data and sanitize responses and logs |
| Denial of service | AI API abuse, oversized uploads, excessive requests and provider outages | Apply quotas, token and upload limits, timeouts, bounded concurrency, edge protection and graceful fallbacks |
| Elevation of privilege | Authorization bypass, privilege escalation and CI supply chain compromise | Enforce role and object permissions in Django, restrict admin and deployment identities, review changes and scan dependencies |

Revisit the model when identity, data flows, provider access or deployment changes. Record residual risk and evidence during review.
