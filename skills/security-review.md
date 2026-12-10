---
name: mavericks-security-review
description: Review Mavericks code and deployment changes against the application security checklist and record defensive verification evidence.
---

# Security review

Read the [master skill](SKILL.md), [checklist](../docs/security/SECURITY_CHECKLIST.md), and [threat model](../docs/security/THREAT_MODEL.md). Identify the affected trust boundaries and reference every relevant checklist control by ID.

- Review authentication, password and session lifecycle, MFA, role permissions and object ownership. Verify cases across users and roles.
- Review API schemas, size limits, response fields, throttling, error filtering, database queries, grants, backups and restore procedures.
- Review browser storage, rendering, CSRF, CORS, CSP, headers, TLS and caching.
- Review Gemini credentials, prompt boundaries, schema validation, redaction, quotas, timeouts and fallbacks. Review private S3 access, encryption, upload quarantine and authorized downloads.
- Review dependency, source and secret scan results, GitHub protection, monitoring and production configuration.
- Map findings and applicable tests to OWASP Top 10, API Security Top 10 and ASVS. Record environment, date, affected controls, severity, reproduction conditions and sanitized evidence. Track remediation and retest. Resolve all Critical and High findings before release.
