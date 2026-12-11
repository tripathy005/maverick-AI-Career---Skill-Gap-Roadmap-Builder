# AGENT.md --- Maverick AI Career & Skill-Gap Roadmap Builder

## 1. Mandatory instructions for every agent

Before inspecting, planning, or changing code:

1.  Read this file completely.
2.  Read `SECURITY.md` before performing security-sensitive work or a
    security audit.
3.  Inspect the existing repository structure and relevant
    implementation before proposing changes.
4.  Treat the current codebase and its configuration as the source of
    truth. Do not assume a file, route, model, feature, or dependency
    exists without checking.
5.  Preserve working functionality. Prefer small, focused changes over
    rewrites.
6.  Explain important assumptions, risks, and any required configuration
    changes.
7.  Update relevant documentation when architecture, workflows,
    environment variables, APIs, data models, or setup steps change.

If instructions conflict, prioritize user instructions, then this file,
then established project conventions. Never silently introduce a
conflicting architecture.

## 2. Project identity

**Project:** Maverick AI Career & Skill-Gap Roadmap Builder

**Purpose:** Build a career-development website that helps students
understand the skills required for a target job role, assess their
current skills, follow a personalized learning roadmap, access relevant
learning resources, and monitor their progress toward career readiness.

This is a student career-development and learning platform, not merely a
video listing site or a generic quiz application.

## 3. Main student workflow

The intended student journey is:

1.  **Registration and sign-in**
    -   A student creates an account and signs in.
    -   The application maintains an authenticated student session/token
        according to the existing authentication design.
2.  **Student profile and onboarding**
    -   Capture relevant education, course/year, target career role,
        existing skills, skills being learned, experience level,
        preferred job location, and resume where applicable.
    -   Validate inputs and allow students to update their profile.
3.  **Skill assessment**
    -   Generate or select assessment questions relevant to the
        student's target role and skill profile.
    -   Record answers and evaluate them using a consistent, explainable
        scoring approach.
    -   Store assessment attempts and skill-wise results.
    -   Do not claim that watching a video or completing a course proves
        mastery.
4.  **Personalized career roadmap**
    -   Compare assessed skills with the skills required for the target
        role.
    -   Identify strengths and skill gaps.
    -   Present an ordered learning path with clear milestones and
        progress tracking.
5.  **Role-based learning resources**
    -   Recommend relevant videos, courses, and other learning resources
        for the target role and missing skills.
    -   Let students track resource completion.
    -   Use permitted APIs and sources; do not use prohibited or brittle
        scraping methods.
6.  **Progress dashboard**
    -   Show assessment history and score trends.
    -   Show roadmap and learning-resource completion separately.
    -   Show skill-wise progress and the student's next recommended
        actions.
    -   Keep progress data accurate and tied to the authenticated
        student.
7.  **Recurring assessment**
    -   Support the planned weekly assessment workflow.
    -   Determine eligibility from stored assessment history and the
        configured schedule/timezone.
    -   Handle repeated requests, boundary times, and concurrent
        submissions safely.
8.  **Resume support**
    -   Allow permitted resume uploads and associated analysis.
    -   Keep uploaded files private.
    -   Treat AI-extracted skills as suggestions until confirmed or
        assessed; never automatically mark a skill as mastered based
        only on resume text.
9.  **Job discovery**
    -   Show relevant opportunities based on role, location, and
        experience.
    -   Keep job discovery accessible independently of roadmap
        completion.
    -   Clearly distinguish verified information from unverified or
        stale listings.

## 4. Agreed technology direction

Use the following architecture unless the project owner explicitly
approves a change:

-   **Frontend:** React, deployed on Vercel.
-   **Backend:** Python, Django, and Django REST Framework, deployed on
    Render.
-   **Database:** Neon-hosted PostgreSQL.
-   **File/object storage:** AWS S3 for resumes and other appropriate
    uploaded files.
-   **AI:** External AI provider accessed from the backend.
-   **Source control:** GitHub.
-   **Data collection:** Python-based integrations/scrapers where
    permitted and appropriate.

The local backend currently lives in the repository's `backend/`
directory. Inspect the repository to confirm the frontend directory and
exact project layout rather than guessing.

Do not introduce Redis, Celery, a separate worker service, CI/CD
pipelines, or other infrastructure without explicit approval. Prefer the
simplest reliable implementation that fits the current project stage.
Long-running work must not be placed in request handlers; use the
currently approved manual or user-triggered approach until a
background-processing design is approved.

## 5. Core engineering expectations

-   Follow the existing code style, app structure, naming conventions,
    and dependency management.
-   Keep business logic out of views/components where practical; use
    clear service/domain functions.
-   Use Django models and migrations for persistent relational data.
-   Use serializers and explicit API contracts for backend/frontend
    communication.
-   Add database constraints and indexes where they protect real
    invariants or query performance.
-   Make ownership and access rules explicit for every user-owned
    record.
-   Keep secrets and privileged operations on the server.
-   Keep S3 objects private by default and use controlled access.
-   Validate and normalize untrusted input at system boundaries.
-   Use transactions for multi-step database changes that must remain
    consistent.
-   Handle duplicate requests, retries, concurrency, and partial
    failures deliberately.
-   Avoid exposing internal errors, secrets, stack traces, or private
    records to users.
-   Add tests for new behavior and update existing tests when behavior
    changes.
-   Do not disable tests, permissions, validation, or security controls
    merely to make a feature pass.

## 6. Data and product principles

-   A student's private data must remain isolated from other students.
-   Assessment scores, skill proficiency, roadmap progress, and resource
    completion are distinct concepts.
-   Store enough provenance to understand where assessment results and
    recommendations came from.
-   AI output is untrusted input: validate its structure and content
    before saving or displaying it.
-   Do not fabricate jobs, learning resources, scores, or assessment
    outcomes.
-   Make loading, empty, error, and retry states understandable in the
    UI.
-   Design for accessibility, responsive layouts, and clear
    student-facing language.
-   Collect only data needed for the product's stated purpose.

## 7. Security baseline

All frontend, backend, database, API, file-storage, AI-integration, and
deployment work must follow a secure-by-default approach. Maintain a
properly secured path across the complete request and data lifecycle.

Agents must consider misuse, authorization failures, data leakage,
malformed input, abuse, and unusual edge cases---not only the normal
happy path. For a structured security review, follow the separate
`SECURITY.md` checklist and report findings with evidence and severity.

Never claim that the application is secure merely because a checklist
was read or a scanner passed.

## 8. Required workflow when making a change

For each task:

1.  Restate the requested outcome and identify affected components.
2.  Inspect the relevant code, tests, configuration, and existing
    documentation.
3.  Identify data-flow, API, permission, and compatibility implications.
4.  Propose the smallest appropriate implementation.
5.  Implement the change without unrelated refactoring.
6.  Add or update tests, including relevant failure and edge cases.
7.  Run the relevant test suite, Django checks, migrations checks,
    lint/type checks, or build commands that are available in the
    repository.
8.  Review the diff for accidental changes, secrets, debug output,
    unsafe defaults, and missing tests.
9.  Update documentation and environment-variable examples where
    necessary.
10. Report what changed, what commands were run, their results, and any
    remaining risks or manual steps.

If a command cannot be run, state that clearly. Never report a test,
scan, deployment, or migration as successful unless it was actually
executed and its result was observed.

## 9. Documentation maintenance

Keep project documentation aligned with the implementation. Update
relevant documentation when changing:

-   Student journeys or product scope.
-   Backend apps, frontend modules, or architecture.
-   Database models, relationships, constraints, or migrations.
-   API routes, request/response formats, or authentication behavior.
-   Environment variables, local setup, or deployment configuration.
-   S3 upload/download behavior or AI-provider integration.
-   Security controls, threat assumptions, or audit procedures.

Do not overwrite useful project decisions with guesses. If a decision is
unclear, record the uncertainty and ask the project owner.

## 10. Definition of done

A task is complete only when:

-   The requested behavior is implemented.
-   Existing related behavior still works.
-   Relevant tests/checks have been run, or unrun checks are explicitly
    listed.
-   Authorization and data ownership have been considered.
-   Relevant edge cases and failure paths have been handled.
-   Documentation has been updated where needed.
-   No secrets, credentials, or private user data have been added to
    source control.
-   The final report clearly states changes, verification, and known
    limitations.
