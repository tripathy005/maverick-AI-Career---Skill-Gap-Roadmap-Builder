---
name: mavericks-development
description: Apply the Mavericks capstone architecture, implementation standards, and release requirements when developing the AI Career and Skill Gap Roadmap Builder.
---

# Mavericks development

## Project context

Students, early-career developers, and career changers need a practical way to compare their skills with a target role and decide what to learn next. Build secure accounts, role selection, skill assessment, gap analysis, weekly roadmaps, mini-project and resource recommendations, progress tracking, readiness analytics, and optional resume analysis.

## Architecture

Use a modular Django monolith with Django REST Framework and PostgreSQL. Keep React presentation, routing and data access separate from domain logic. The frontend stack is Vite, Tailwind CSS, React Router, Axios, Lucide, Recharts, React Hook Form, Zod, and TanStack React Query. Django owns authorization, calls Gemini, and intermediates access to private AWS S3 objects. Use Git and GitHub.

## Frontend standards

Use JavaScript and JSX, functional components, hooks, and reusable UI. Support responsive layouts, keyboard use, visible focus, labels, and semantic HTML. Validate forms on the client and treat server validation as authoritative. Use the approved Axios client, safe errors, and HTTPS in production. Render untrusted content as text. Keep credentials and sensitive browser state out of bundles and persistent browser storage.

## Backend and database standards

Use standard Python and Django conventions, the ORM, DRF serializers, and versioned APIs. Validate at the server boundary. Enforce permissions per action and per owned object. Return safe errors and filter response fields. Apply PostgreSQL schema changes through migrations. Use foreign keys, constraints, parameterized queries, TLS, least-privilege roles, and tested backups and restoration.

## AI standards

Keep Gemini credentials in server-side environment configuration. Centralize prompts and treat user or resume content as untrusted input. Request structured JSON, validate it against explicit schemas, and impose input and output token limits, request timeouts, and per-user rate limits. Return a clear fallback on failure. Redact prompts and personal data from logs. Never fabricate an AI result or execute AI-generated commands.

## Security standards

Use the [55-point checklist](../docs/security/SECURITY_CHECKLIST.md) and [security review skill](security-review.md) as they become available. Cover authentication, password hashing, authorization, API and browser protections, database access, AI inputs and outputs, private storage, privacy, secret handling, dependency scans, and security testing.

## Git collaboration

Use main as the primary branch. Each teammate makes meaningful commits with their own GitHub-associated identity on a feature branch and opens a PR for review before merge. Keep secrets out of Git. Record real contributions with accurate authorship.

Use read-only Git inspection during setup. Preserve staged and unstaged work. Obtain explicit approval before staging, committing, or pushing. Group related changes into milestones. Do not automatically create or switch branches, change Git configuration, rewrite history, or force-push.

Suggested branches include feature/frontend, feature/backend, feature/authentication, feature/ai-integration, feature/roadmap, feature/progress-tracking, feature/security, and feature/deployment.

## USBM × Mohs10 capstone compliance

Use a public GitHub repository, individual contributions, and structured AI skills committed before major code generation. Deliver real AI integration and a public live deployment. Resolve all Critical and High vulnerabilities before submission. Provide a complete README, architecture diagram, team contributions, local setup, two or three actual screenshots, and the repository and deployment URLs. The supplied deadline is **13 December 2026 at 11:59 PM IST**.

## Definition of done

Meet the approved requirements and applicable security controls, handle errors and edge cases, run relevant tests, update documentation, and report actual verification results and limitations.
