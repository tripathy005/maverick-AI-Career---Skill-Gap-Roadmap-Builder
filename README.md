# Maverick Skills

<img src="frontend/public/logo.png" alt="Maverick Skills logo" width="112">

**AI Career & Skill Gap Roadmap Builder** · Team Maverick

[Live application](https://maverick-ai-career-skill-gap-roadma.vercel.app/) · [GitHub repository](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder)

Maverick Skills helps students, early-career developers and career changers decide what to learn for a specific role. A learner can choose a career target, practice the active roadmap checkpoint, see which skills have enough evidence to measure, and find resources and opportunities relevant to that role. Assessment scores, demonstrated skills, roadmap participation, and resource completion each describe a different part of that journey.

| Team Maverick |
| --- |
| Satyaprakash Tripathy |
| Aditya Narayan Panda |
| Akash Das |
| Badal Dalai |
| Alok Kumar Padhy |

## Contents

- [Features and scope](#features-and-scope)
- [Application screenshots](#application-screenshots)
- [Technology](#technology)
- [Architecture and data flow](#architecture-and-data-flow)
- [Assessment, roadmap and learning logic](#assessment-roadmap-and-learning-logic)
- [AI and external integrations](#ai-and-external-integrations)
- [Data model and lifecycle](#data-model-and-lifecycle)
- [API reference](#api-reference)
- [Local setup and deployment](#local-setup-and-deployment)
- [Security Architecture & Verified Protections](#security-architecture--verified-protections)
  - [Security Overview](#security-overview)
  - [Security Achievement Summary](#security-achievement-summary)
  - [Successfully Verified Security Features](#successfully-verified-security-features)
  - [Direct Database Access Protection](#direct-database-access-protection)
  - [Unauthorized Direct Backend API Access Protection](#unauthorized-direct-backend-api-access-protection)
  - [Security Achievement Explanation](#security-achievement-explanation)
- [Verification and repository guide](#verification-and-repository-guide)

## Features and scope

| Feature | State | What the repository supports |
| --- | --- | --- |
| Accounts | Implemented | Registration, sign-in, session restoration, logout, and password recovery through Gmail REST. After authentication, the route guard checks onboarding before opening the workspace. [Auth API](backend/AUTHENTICATION.md) · [Route guard](frontend/src/routes/ProtectedRoute.jsx) |
| Student profile | Implemented | Required onboarding and section-based profile editing for education, experience, career goals, skills, projects, and certification names. [Profile integration](docs/STUDENT_PROFILE_INTEGRATION.md) |
| Private documents | Implemented with configuration | Store one replaceable resume and multiple certificates. The API authorizes downloads and removal. Certification names are profile fields with a separate lifecycle from uploaded files. [Onboarding API](backend/ONBOARDING.md) |
| Assessments | Implemented | Generate a checkpoint exam, answer one question at a time, resume, review scores and answer feedback, and track actual daily attempts and expiry. [Assessment implementation](backend/apps/assessments/) · [Assessment UI](frontend/src/pages/Assessments.jsx) |
| Roadmaps and skill gaps | Implemented | Enroll in a versioned role template, advance through ordered checkpoints, and measure skill gaps from submitted answers when sufficient evidence exists. [Roadmap guide](backend/ROADMAPS.md) |
| Learning Hub | Implemented with provider configuration | Video and course recommendations, saved resources, and completion tracking. Coverage depends on valid results from the shared catalog or a collection run. [Learning guide](backend/LEARNING_RESOURCES.md) |
| Jobs and internships | Available | Role recommendations, filters, safe description rendering, outbound application links, and session bookmarks. [Jobs UI](frontend/src/pages/Jobs.jsx) · [Job API](backend/apps/job_opportunities/urls.py) |
| Resume analysis | Conditional integration | Optional ATS CV Maker parsing and scoring with explicit consent and a build-time flag. The ATS provider supplies the score. The profile area handles private document storage. [Resume Analyzer](frontend/src/pages/ResumeAnalyzer.jsx) |
| Future scope | Planned | Weekly assessment eligibility, server-persisted job bookmarks, and standalone mini-project recommendations and tracking. The current app supports profile project history and daily assessment limits. |

The app is an educational planning tool. Its scores reflect the available assessment evidence. Catalog freshness, source availability, and AI output quality affect recommendations. Employers make hiring decisions, and external sites govern applications and learning content.

## Application screenshots

Browse the desktop and mobile walkthrough of the public pages, onboarding, and student workspace. [Screenshot gallery](docs/screenshots/README.md)

## Technology

Versions are pinned requirements or lockfile resolutions at the reviewed revision. Hosted runtime and provider overrides require separate evidence.

| Layer | Tools and versions | Purpose |
| --- | --- | --- |
| UI | React and React DOM 19.3.1, React Router DOM 7.18.7 | JavaScript and JSX views, client navigation, protected routes |
| Styling and feedback | Tailwind CSS 4.3.5, Lucide React 1.89.0, Recharts 3.11.3, Sonner 2.0.8 | Responsive styling, icons, charts, notifications |
| Data and forms | TanStack React Query 5.108.7, Axios 1.22.0, React Hook Form 7.93.0, resolvers 7.0.13, Zod 4.6.7 | Account-scoped API caching, HTTP requests, form state and validation |
| External text | React Markdown 10.1.0 | Render untrusted descriptions as text and supported Markdown elements with restricted links |
| Build and development | Vite 8.4.2, React Vite plugin 6.3.1, Tailwind Vite integration 4.3.5, ESLint 10.16.0, @eslint/js 10.0.1, React Hooks plugin 7.1.1, React Refresh plugin 0.5.8, globals 17.15.0, Prettier 3.10.2 | Development server, production bundling, lint and formatting |
| REST backend | Django 5.2.20 LTS, Django REST Framework 3.18.3, drf-spectacular 0.28.0, asgiref 3.13.0 | ORM, authentication, moderation through Django admin, REST validation, OpenAPI, framework adapters |
| Persistence | PostgreSQL, with Neon as the documented hosted service, Psycopg and psycopg-binary 3.3.10, dj-database-url 3.1.2 | Relational records, migrations, locks and constraints, TLS-aware connection configuration |
| Security and configuration | Simple JWT 5.5.1, PyJWT 2.15.1, django-cors-headers 4.9.0, python-dotenv 1.2.4 | Signed access and refresh tokens, blacklist, origin allowlists, local environment loading |
| File storage | AWS S3 via boto3 1.44.23 | Private user documents and short-lived downloads |
| Deployment | Vercel, Render, Gunicorn 23.0.0, WhiteNoise 6.9.0 | Static SPA, same-origin API routing, WSGI backend, collected static assets |
| Other backend dependencies | sqlparse 0.6.1, tzdata 2026.6 | SQL parsing and IANA timezone data |
| Integrations and collaboration | OpenRouter, Apify, Gmail REST with OAuth 2.0, conditional ATS CV Maker, GitHub and GitHub Actions | Model inference, external catalog collection, recovery messages, resume analysis, source collaboration and scheduled learning refresh |
| Verification tools | Django test runner, DRF APIClient, Python unittest mocks, npm scripts, Git | API and provider tests, local lint/build, change inspection |

See the [frontend manifest](frontend/package.json), [npm lockfile](frontend/package-lock.json), and [Python requirements](backend/requirements.txt). The build requires Node 20.19+ on the 20.x line or 22.12+. Local checks used Node 22.20.0, npm 10.9.3, and Python 3.14.3. The learning workflow pins Python 3.13.

## Architecture and data flow

### System architecture

```mermaid
flowchart LR
    Browser["Student browser"] --> Edge["React SPA and routing on Vercel"]
    Edge -->|"Same-origin API proxy"| API["Django REST API on Render"]
    Edge -->|"Conditional ATS proxy"| ATS["ATS CV Maker"]
    API <-->|"TLS and ORM"| DB[("PostgreSQL")]
    API <-->|"Document CRUD and signing"| S3[("Private S3")]
    Browser -->|"Authorized download URL"| S3
    API <-->|"Structured JSON"| AI["OpenRouter"]
    API <-->|"Collection runs"| Apify["Apify"]
    API -->|"OAuth and message delivery"| Gmail["Google OAuth and Gmail"]
    Actions["GitHub Actions learning refresh"] --> DB
    Actions --> AI
    Actions --> Apify
```

### Student workflow

```mermaid
flowchart TD
    Visit["Open Maverick Skills"] --> Session{"Existing session?"}
    Session -->|Yes| Verify["Restore and verify session"]
    Session -->|No| SignIn["Register or sign in"]
    SignIn --> Verify
    Verify --> Profile{"Onboarding complete?"}
    Profile -->|No| Setup["Complete student profile"]
    Profile -->|Yes| Workspace["Open student workspace"]
    Setup --> Workspace
    Workspace --> Roadmap["Open or create role roadmap"]
    Roadmap --> Exam["Start or resume checkpoint exam"]
    Exam --> Results["Review score, gaps and checkpoint progress"]
    Results --> Learn["Practice with recommended resources"]
    Learn --> Exam
    Workspace --> Jobs["Explore jobs and internships"]
    Workspace --> Resume["Manage documents or opt into ATS analysis"]
```

### DFD level 0

The context diagram treats hosted components as one system. The next level uses the same external entities and exchanges.

```mermaid
flowchart LR
    Student["Student"] <-->|"Account, profile, study, search and files"| App(("0 Maverick Skills"))
    App <-->|"JSON requests and generated content"| AI["OpenRouter"]
    App <-->|"Collection queries and provider results"| Search["Apify"]
    App <-->|"OAuth and delivery outcome"| Mail["Google OAuth and Gmail"]
    App <-->|"Consented file and analysis outcome"| ATS["ATS CV Maker"]
```

### DFD level 1

```mermaid
flowchart LR
    S["Student"] <-->|"Credentials, sessions and recovery"| P1(("1 Accounts"))
    S <-->|"Profile and document requests"| P2(("2 Profile and documents"))
    S <-->|"Exam actions, results and roadmap"| P3(("3 Assessments and roadmap"))
    S <-->|"Search, recommendations and resource activity"| P4(("4 Catalogs and learning"))
    S <-->|"Consent, file and analysis"| P5(("5 ATS integration"))
    P1 <--> D1[("D1 PostgreSQL")]
    P2 <--> D1
    P2 <--> D2[("D2 Private S3 objects")]
    P3 <--> D1
    P4 <--> D1
    P1 <-->|"OAuth and delivery outcome"| Mail["Google OAuth and Gmail"]
    P3 <-->|"Prompts and generated JSON"| AI["OpenRouter"]
    P4 <-->|"Topic plans"| AI
    P4 <-->|"Collection queries and provider results"| Search["Apify"]
    P5 <-->|"Consented file and analysis outcome"| ATS["ATS CV Maker"]
```

### DFD level 2

**Process 3 · Assessments and roadmap**

```mermaid
flowchart LR
    S["Student"] -->|"Start or resume"| A(("3.1 Validate and generate exam"))
    A <-->|"Profile, history, lease and validated questions"| DB[("D1 PostgreSQL")]
    A <-->|"Minimized checkpoint context and JSON"| AI["OpenRouter"]
    A -->|"Questions with answer visibility controlled by the API"| S
    S -->|"Selected option or answer set"| B(("3.2 Lock, score and finalize"))
    B <-->|"Questions, answers, result, growth and checkpoint transition"| DB
    B -->|"Permitted feedback and result"| S
    S <-->|"Roadmap, progress and skill gaps"| C(("3.3 Enroll and derive progress"))
    C <-->|"Templates, enrollment and answer evidence"| DB
    C <-->|"Role context and new template JSON when needed"| AI
```

**Processes 2 and 5 · Private documents and optional resume analysis**

```mermaid
flowchart LR
    S["Student"] <-->|"Profile changes and owned document metadata"| P(("2.1 Authorize and validate"))
    P <-->|"Profile, ownership and document metadata"| DB[("D1 PostgreSQL")]
    S -->|"Upload, replace, remove or download"| O(("2.2 Manage owned objects"))
    O <-->|"Owner-scoped object records"| DB
    O <-->|"Private object operations and signing"| S3[("D2 Private S3 objects")]
    O -->|"Short-lived download authorization or change status"| S
    S <-->|"Selected file, explicit consent and displayed result"| R(("5.1 Analyze selected resume"))
    R <-->|"Multipart file, provider response"| ATS["ATS CV Maker"]
```

**Processes 1 and 4 · Email and external catalogs**

```mermaid
flowchart LR
    S["Student"] <-->|"Account actions and generic recovery response"| A(("1.1 Account eligibility and recovery"))
    A <-->|"Account, token state and recovery eligibility"| DB[("D1 PostgreSQL")]
    A <-->|"OAuth exchange and send status"| Mail["Google OAuth and Gmail"]
    S <-->|"Search, recommendations and resource activity"| C(("4.1 Shared catalogs and activity"))
    C <-->|"Subscriptions, cached topics, publications and activity"| DB
    C <-->|"Role and skill topic plan"| AI["OpenRouter"]
    C <-->|"Bounded collection queries and provider results"| Apify["Apify"]
```

The diagrams use standard flowchart, ER and sequence syntax. [GitHub Mermaid documentation](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams)

## Assessment, roadmap and learning logic

### Assessment lifecycle and scoring

1. Django validates the completed profile, target role and active checkpoint. It reserves a per-student generation lease, then checks the attempt quota. The first level is 1. For that student and role, the next level is `min(previous generated level + 1, 10)`, independent of score.
2. OpenRouter proposes ten multiple-choice questions. The server requires four distinct A–D options, one valid key, a permitted skill and topic, bounded text and matching difficulty. It checks normalized fingerprints and token Jaccard similarity of at least 0.80 against the candidate paper, the preceding generated exam for the role, and the most recently submitted exam for the same checkpoint. Older questions may recur. Django stores the paper, model identifier, prompt version, prior-attempt reference, sequence and expiry atomically after rechecking the lease, quota and checkpoint.
3. The workspace queries eligibility, history and usage in the overview. A saved exam returns questions with `answer: null` until submitted for each question. The answer call records one immutable selection, then returns correctness, the correct option and an explanation for that question. The bulk submission endpoint accepts a full untouched paper. The final answer commits the result, career growth and eligible checkpoint transition together. Results and history are scoped to the authenticated student.
4. A committed generation consumes one daily attempt, including later expired or unfinished exams. Default eligibility is five attempts per local calendar day in `Asia/Kolkata`, with a server-computed reset at the next midnight. An exam defaults to 60 minutes from publication. In-progress, quota and expiry responses are distinct. Provider and validation failures before publication do not consume an attempt. After a timeout, ambiguous 5xx or conflict, the frontend can check the overview and reopen an already-published exam through bounded read-only checks. [Generation](backend/apps/assessments/generation.py) · [Policy](backend/apps/assessments/policy.py) · [Scoring](backend/apps/assessments/scoring.py) · [Recovery](frontend/src/utils/assessmentRecovery.js)

Each question has equal weight. Let `C` be the number of correct stored selections, `N` the number of questions, and `G` the existing career-growth score.

| Measure | Calculation |
| --- | --- |
| Correct / incorrect | `C` and `N − C`. Django compares each selection with the stored key. |
| Assessment score | `round_half_up(100 × C / N, 2)` |
| Candidate growth points | `round_half_up(C / 5, 2)`. At most 2.00 for ten questions. |
| New career growth and award | `min(100, G + candidate points)`, rounded to two decimals. Award equals new growth minus `G`. |
| Dashboard history | Number of completed and in-progress exams, arithmetic mean and best score across completed exams, and individual historical scores. |

For example, 9 correct of 10 yields 90.00% and 1.80 candidate growth points. At a previous growth score of 99.00, the new score is 100.00 and the actual award is 1.00. [Policy and rounding](backend/apps/assessments/policy.py)

### Roadmap and demonstrated skill

Roadmap templates are published and versioned per role. A student’s enrollment pins its template version, and switching roles preserves the prior enrollment. OpenRouter is used when a suitable published template is missing, within a per-role lease. Validation bounds an ordered template to 4–10 checkpoints, 3–90 days each, and at most 730 total days. Each checkpoint provides scoped topics, objectives, prerequisites, activities, expected outcomes and canonical skills. The app presents day-based checkpoints and can display durations in weeks. [Template validation](backend/apps/roadmaps/validation.py) · [Enrollment services](backend/apps/roadmaps/services.py)

| Measure | Source and rules |
| --- | --- |
| Checkpoint progress | `100 × min(qualifying days, duration) / duration`. Each local date with a completed assessment for that checkpoint counts once, irrespective of how many exams were submitted that day. |
| Overall roadmap progress | `100 × sum(min(qualifying days, duration)) / sum(checkpoint durations)`. The duration weights each checkpoint. |
| Advancement | On a submitted assessment, the active checkpoint advances when the required number of days is reached and any configured accuracy gate passes. `ROADMAP_COMPLETION_MIN_ACCURACY` defaults to 0 (off). When enabled, it compares the mean score of up to the latest five completed checkpoint attempts against the threshold. |
| Proficiency by skill | `100 × correct / answered` for up to the latest 50 completed-assessment answers per canonical skill and target role, drawn from a bounded 5,000-row scan. Fewer than three answers produce insufficient evidence. Zero answers produce the unassessed state. |
| Gap and priority | `max(0, target − proficiency)` with an 80% default target. The API returns checkpoint order and evidence guidance. Unmeasured skills point to assessment, measured gaps to practice and reassessment, and at-target skills to maintenance. The gap colors separate zero, up to 20 percentage points, and larger gaps. |
| Evidence confidence | Low at 3–9 answers, medium at 10–29, high at 30 or more. These categories describe evidence volume. |
| Readiness dashboard | Shows the capped career-growth score, count of roadmap skills at target, remaining gaps, unassessed skills, and suggested next action. There is no separate weighted job-readiness prediction. |

Two qualifying days on a five-day checkpoint give 40% progress. Answering three of four questions correctly for a skill gives 75% demonstrated proficiency, a 5-percentage-point gap at the default target, and low evidence confidence. [Progress rules](backend/apps/roadmaps/progress.py) · [Skill measurements](backend/apps/roadmaps/skills.py) · [Dashboard](frontend/src/pages/Dashboard.jsx)

Learning personalization has a separate skill-stage calculation over up to ten recent completed role assessments. Tiers map to exam levels 1–3, 4–6, and 7–10. At least three answers in a tier with at least 70% accuracy establish mastery at that tier. The next tier after the highest mastered tier becomes the learning stage, capped at advanced. Overall skill answer accuracy below 50% is a weak-skill signal. Profile levels provide a fallback for planning when assessed evidence is insufficient. Saving, starting and completing a resource update `StudentResource` and do not advance proficiency or checkpoints. [Skill stages](backend/apps/assessments/skill_stages.py) · [Learning activity](backend/apps/learning_resources/student_activity.py)

### Assessment generation and submission sequence

```mermaid
sequenceDiagram
    actor S as Student
    participant UI as React workspace
    participant API as Django assessments
    participant DB as PostgreSQL
    participant AI as OpenRouter
    S->>UI: Start checkpoint exam
    UI->>API: POST generate
    API->>DB: Check eligibility and reserve generation lease
    API->>AI: Bounded checkpoint context and JSON schema
    AI-->>API: Proposed paper
    alt Valid distinct paper and active checkpoint
        API->>DB: Recheck quota and lease, persist paper and questions
        API-->>UI: 201 with unanswered question data
    else Provider or validation failure
        API-->>UI: Safe error and availability guidance
    end
    S->>UI: Submit answer
    UI->>API: POST answer
    API->>DB: Lock and validate ownership, expiry and uniqueness
    API->>DB: Persist selected option and correctness
    opt Final answer
        API->>DB: Commit result, growth and qualifying checkpoint progress
    end
    API-->>UI: Feedback for the submitted question
    UI->>API: GET result after completion
    API-->>UI: Score and authorized answer review
```

## AI and external integrations

| Integration | Actual responsibility and safeguards |
| --- | --- |
| OpenRouter shared client | `OPENROUTER_MODEL` defaults to `meta/muse-ember-1.1:free`. Requests use `OPENROUTER_BASE_URL` and a backend-only `OPENROUTER_API_KEY`. The client requests strict JSON schema, enforces HTTPS and disables redirects, caps response bytes, and retries transient failures within a deadline. Defaults are 60 seconds per request, 2 retries and 6,000 output tokens, with bounded configuration. Invalid configuration, provider authentication failures and other non-retryable errors fail promptly. |
| Assessment generation | Prompt `assessment-v4` and difficulty algorithm `linear-v1`. Context contains role, domain, experience, checkpoint constraints and limited prior question/answer text. Names, emails, institutions and uploaded documents are excluded from this payload. Default overall budget is 90 seconds and up to three generation attempts. The first attempt allows at most one transport retry. For `meta/muse-ember-1.1` and `meta/muse-ember-1.1:free` the request sets low reasoning effort. Django validates first and computes all results from stored answers. |
| Roadmap generation | Prompt `roadmap-v1` uses role/domain and an allowed skill vocabulary, with 90 seconds and two generation attempts by default. A valid existing published template is reused. When generation fails, the request returns a safe error and can be retried. |
| Learning topic planning | Prompt `topics-v1` plans topics for shared role/skill/stage keys. It validates returned batch indexes and simple topic phrases, caches valid plans (default seven days), and falls back to skill/stage queries when a plan is unavailable. Default global planning bounds are ten AI calls and 300 seconds. |
| Learning resource discovery | Apify Actor `apify/google-search-scraper` collects search results. The pipeline normalizes and filters video/course candidates, including YouTube links. It uses a bounded result count, time and spending budget. There is no YouTube Data API client in this repository. Partial catalog coverage and prior results can remain available. |
| Job discovery | The supported Apify jobs adapter is `agentx/all-jobs-scraper`, configured by `APIFY_JOBS_ACTOR_ID`. It supplies normalized employer, application and posting data with freshness metadata. Matching uses deterministic ranking and validates external links. Collection has per-user/global capacity and actor time/cost limits. |
| Password recovery | Gmail REST uses HTTPS and OAuth refresh-token exchange, with `gmail.send` scope and sender/configuration checks. Public recovery replies remain generic for eligible and ineligible accounts. Provider failures produce sanitized events. Gmail acceptance and recipient delivery are separate outcomes. |
| ATS CV Maker | When `VITE_ATS_UPLOADS_ENABLED=true`, a consenting user can submit a supported file for parsing and a provider score. The client uses a 120-second timeout and validates the response, including a finite 0–100 score. Partial output can be displayed if only one call succeeds. ATS credentials, model ID, scoring method and provider retention are outside repository evidence. |

The [environment example](backend/.env.example) offers alternate model choices, including `openrouter/free`, `nvidia/nemotron-3-ultra-550b-a55b:free`, `nvidia/nemotron-3.5-super-vl:free`, `nvidia/nemotron-3.5-lightning:free`, `google/gemma-4-31b-it:free`, and `google/gemma-4-26b-a4b-it:free`. The shared OpenRouter client uses the selected model. Apify identifiers refer to collection actors. [Shared provider code](backend/apps/ai_engine/openrouter.py) · [Learning provider](backend/apps/learning_resources/provider.py) · [Jobs adapter](backend/apps/job_opportunities/agentx_adapter.py) · [ATS requests](frontend/src/api/resumeApi.js)

## Data model and lifecycle

A Django `User` owns profile records and files, role enrollments, exam attempts, growth history and learning activity. Role templates and catalog items are shared. Recommendations and search subscriptions join shared data to a profile. The diagrams omit descriptive fields and show the main stored relationships. Unless shown otherwise, `id` is the model’s primary key.

### Domain overview

```mermaid
flowchart LR
    User["Django User"] --> Profile["OnboardingProfile and documents"]
    User --> Exam["Assessment and CareerGrowth"]
    User --> Enrollment["RoadmapEnrollment"]
    User --> Activity["StudentResource"]
    Template["CareerRoadmapTemplate"] --> Enrollment
    Checkpoint["RoadmapCheckpointTemplate"] --> Exam
    Profile --> Learning["ProfileResult and SearchSubscription"]
    Profile --> Jobs["JobRecommendation and JobSubscription"]
```

### Accounts and private documents

```mermaid
erDiagram
    User ||--o| OnboardingProfile : owns
    User ||--o| Resume : owns
    User ||--o{ Certificate : owns
    OnboardingProfile ||--o{ Knowledge : lists
    OnboardingProfile ||--o{ PreviousProject : lists
    User {
        integer id PK
        string username UK
    }
    OnboardingProfile {
        bigint id PK
        integer user_id FK
        string target_job_role
        boolean completed
    }
    Knowledge {
        bigint id PK
        bigint profile_id FK
    }
    PreviousProject {
        bigint id PK
        bigint profile_id FK
    }
    Resume {
        bigint id PK
        integer user_id FK
        string s3_key
    }
    Certificate {
        uuid id PK
        integer user_id FK
        string s3_key
        string sha256
    }
```

One profile and one resume per user are one-to-one relations. Certificates are unique by user and SHA-256. `UploadedDocument` is an abstract model used by `Resume` and `Certificate`. The Django user model also underlies staff/admin access and Simple JWT’s outstanding and blacklisted token records. [Onboarding models](backend/apps/onboarding/models.py) · [Onboarding migrations](backend/apps/onboarding/migrations/)

### Assessment and roadmap

```mermaid
erDiagram
    User ||--o{ RoadmapEnrollment : enrolls
    User ||--o{ Assessment : takes
    User ||--o{ AssessmentQuestion : scopes
    User ||--o| CareerGrowth : accumulates
    User ||--o{ GrowthHistory : owns
    User ||--o{ SkillStage : demonstrates
    User ||--o| GenerationLease : reserves
    CareerRoadmapTemplate ||--o{ RoadmapCheckpointTemplate : contains
    CareerRoadmapTemplate ||--o{ RoadmapEnrollment : pins
    RoadmapEnrollment ||--o{ CheckpointProgress : tracks
    RoadmapCheckpointTemplate ||--o{ CheckpointProgress : defines
    RoadmapCheckpointTemplate o|--o{ Assessment : scopes
    Assessment o|--o{ Assessment : precedes
    Assessment ||--o{ AssessmentQuestion : contains
    Assessment ||--o{ StudentAnswer : records
    AssessmentQuestion ||--o| StudentAnswer : locks
    Assessment ||--o| AssessmentResult : yields
    Assessment ||--o| GrowthHistory : awards
    CareerRoadmapTemplate {
        uuid id PK
        string role_key
        int version
    }
    RoadmapCheckpointTemplate {
        bigint id PK
        uuid roadmap_id FK
        int order
    }
    RoadmapEnrollment {
        uuid id PK
        integer student_id FK
        uuid template_id FK
    }
    CheckpointProgress {
        bigint id PK
        uuid enrollment_id FK
        bigint checkpoint_id FK
    }
    Assessment {
        uuid id PK
        integer student_id FK
        uuid previous_assessment_id FK
        bigint checkpoint_id FK
        int sequence_number
    }
    AssessmentQuestion {
        uuid id PK
        uuid assessment_id FK
        integer student_id FK
        int question_number
    }
    StudentAnswer {
        bigint id PK
        uuid assessment_id FK
        uuid question_id FK
    }
    AssessmentResult {
        bigint id PK
        uuid assessment_id FK
    }
    CareerGrowth {
        bigint id PK
        integer student_id FK
    }
    GrowthHistory {
        bigint id PK
        integer student_id FK
        uuid assessment_id FK
    }
    SkillStage {
        bigint id PK
        integer student_id FK
        string skill
    }
    GenerationLease {
        bigint id PK
        integer student_id FK
    }
    RoadmapGenerationLease {
        bigint id PK
        string role_key UK
    }
```

Constraints cover student/role/assessment sequence, question number per attempt, one answer per question, one result and growth entry per attempt, student/skill stage, role/template version, and checkpoint order within a template. Partial unique constraints enforce one published template per role, one active enrollment per student, and one active checkpoint per enrollment. The role generation lease uses a unique role key with no template FK. [Assessment models](backend/apps/assessments/models.py) · [Roadmap models](backend/apps/roadmaps/models.py)

### Learning catalog and activity

```mermaid
erDiagram
    User ||--o{ StudentResource : tracks
    Resource ||--o{ StudentResource : records
    Resource ||--o{ ResourceSnapshot : versions
    ResourceSnapshot o|--o{ Resource : latest_for
    Resource ||--o{ RoleResource : tags
    Resource ||--o{ SkillResource : tags
    CollectionRun ||--o{ ResourceSnapshot : captures
    CollectionRun o|--o| CollectionState : active_for
    CollectionRun ||--o{ ProfileResult : publishes
    OnboardingProfile ||--o{ ProfileResult : receives
    ProfileResult ||--o{ Recommendation : ranks
    ResourceSnapshot ||--o{ Recommendation : refers_to
    OnboardingProfile ||--o| ProfilePublication : has
    ProfileResult ||--o| ProfilePublication : backs
    OnboardingProfile ||--o{ SearchSubscription : follows
    CollectionRequest ||--o{ SearchSubscription : groups
    Resource {
        uuid id PK
        uuid latest_snapshot_id FK
        string platform
        string external_id
    }
    ResourceSnapshot {
        bigint id PK
        uuid run_id FK
        uuid resource_id FK
    }
    ProfileResult {
        bigint id PK
        uuid run_id FK
        bigint profile_id FK
    }
    ProfilePublication {
        bigint profile_id PK, FK
        bigint result_id FK
    }
    Recommendation {
        bigint id PK
        bigint result_id FK
        bigint snapshot_id FK
        int rank
    }
    SearchSubscription {
        uuid id PK
        uuid request_id FK
        bigint profile_id FK
    }
    StudentResource {
        bigint id PK
        integer student_id FK
        uuid resource_id FK
    }
    TopicPlan {
        bigint id PK
        string role
        string skill
        string level
    }
```

Identities are unique by resource platform/external ID, student/resource, run/resource and run/profile. A publication points to one result. Recommendations enforce unique rank and snapshot per result. Requests deduplicate active work by key, subscriptions are unique by profile/request, and topic plans are unique by role/skill/level. `CollectionState` is a singleton. [Learning models](backend/apps/learning_resources/models.py)

### Jobs catalog

```mermaid
erDiagram
    Job ||--o{ JobIdentity : identifies
    Job ||--o{ JobSnapshot : versions
    JobSnapshot o|--o{ Job : latest_for
    Job ||--o{ JobRole : tags
    Job ||--o{ JobSkill : tags
    JobRun ||--o{ JobSnapshot : captures
    JobRun o|--o| JobCollectionState : active_for
    JobRun ||--o{ JobRecommendation : publishes
    JobSnapshot ||--o{ JobRecommendation : refers_to
    OnboardingProfile ||--o{ JobRecommendation : receives
    OnboardingProfile ||--o{ JobSubscription : follows
    JobRequest ||--o{ JobSubscription : groups
    Job {
        uuid id PK
        bigint latest_snapshot_id FK
    }
    JobIdentity {
        string key PK
        uuid job_id FK
    }
    JobSnapshot {
        bigint id PK
        uuid job_id FK
        uuid run_id FK
    }
    JobRecommendation {
        bigint id PK
        bigint profile_id FK
        bigint snapshot_id FK
        uuid run_id FK
        int rank
    }
    JobSubscription {
        uuid id PK
        bigint profile_id FK
        uuid request_id FK
    }
```

Unique job constraints cover job/run snapshots, profile/run ranks, profile/request subscriptions and active request keys. `JobCollectionState` is a singleton. [Job models](backend/apps/job_opportunities/models.py)

### Retention and ownership

- PostgreSQL stores profiles, exam evidence, enrollment and progress, recommendations, resource activity, provider provenance, and document metadata. Vercel serves client assets and proxies requests.
- The application stores resume/certificate bytes in private S3 and stores metadata and keys in PostgreSQL. Resume replacement and certificate removal update ownership records and perform object cleanup. Short-lived download links last five minutes.
- Learning catalog collection stores normalized resources and snapshots in PostgreSQL. The collection routine clears raw learning-provider payloads older than 30 days. Recommendations and normalized records have a separate lifecycle. [Learning retention](backend/LEARNING_RESOURCES.md)
- ATS receives the selected file only after explicit consent in the application UI. The ATS path is separate from the owned-document upload and has a client-side 5,000,000-byte limit. Job listings show freshness information. Employers and providers manage application status.

## API reference

Django uses `/api/v1/` as the prefix. Default API authentication is a Bearer access token and default permission is authenticated access. JSON is the default format. Upload actions use multipart, and cookie-backed auth actions use CSRF validation. Success fields vary by route. Read `success`, `error_code`, `message`, `errors`, pagination fields and `Retry-After` where provided. Example routes below retain their trailing slashes. [API overview](backend/API_DOCUMENTATION.md) · [URL configuration](backend/config/urls.py)

| Prefix | Method and path | Contract and common statuses |
| --- | --- | --- |
| `/api/v1/` | `GET, HEAD health/` | Public liveness, 200. Reports the process, with no database or provider health assertion. |
| `auth/` | `POST register/`, `POST login/`, `GET csrf/` | Public. Register 201, login 200, validation 400, invalid credentials 401. Login takes the CSRF token returned by `csrf/`. |
| `auth/` | `POST token/refresh/`, `POST logout/`, `GET me/` | Refresh takes the HttpOnly cookie and CSRF token, returns a new access token and rotates the cookie. Logout requires auth and CSRF. Me requires auth. Success 200, or 401/403 when session or security checks fail. |
| `auth/` | `POST forgot-password/`, `POST reset-password/` | Public with CSRF. The recovery request takes email and returns generic 200 on valid accepted input. Reset takes `uid`, `token`, `password`, and `confirm_password`. Validation 400, throttle 429. |
| `onboarding/` | `GET options/`, `GET, POST, PATCH profile/` | Authenticated options and owned profile. GET can return `profile: null`. Create 201, update 200, missing profile on update 404. |
| `onboarding/` | `GET, POST, DELETE resume/`, `GET resume/download/` | Owned metadata; upload/replace multipart `file`; delete; issue temporary URL. Creation 201, replacement 200, missing file 404, storage unavailable 503. |
| `onboarding/` | `GET, POST certificates/`, `DELETE certificates/{id}/`, `GET certificates/{id}/download/` | List/upload repeated multipart `files`, remove or sign an owned file. Upload 201, missing/foreign record 404. |
| `assessments/` | `GET overview/`, `POST generate/`, `GET {id}/` | Overview includes checkpoint, history, difficulty, active attempt and usage. Generate returns 201 with validated questions. Detail returns 200 with minimal answer visibility. |
| `assessments/` | `POST {id}/answer/`, `POST {id}/submit/`, `GET {id}/result/`, `GET history/`, `GET growth/`, `GET daily-usage/` | One-answer body uses `question_id` and `selected_answer`. Bulk body uses `answers`. Reads are owned. Expect 200, 400 invalid answers, 404 missing/foreign record, 409 duplicate/expired/incomplete state, 429 quota/throttle, 503 generation unavailable. History defaults to ten per page, maximum fifty. |
| `roadmaps/` | `POST /`, `GET current/`, `GET current/skill-gap/`, `GET current/checkpoints/{id}/` | Create or reuse the enrolled role template with optional `target_role`. 201 for new enrollment, 200 for an existing one or successful read. 404 for missing state, 409 on applicable conflicts, 429 throttle, 503 provider unavailable. |
| `resources/` | `GET videos/`, `GET courses/`, `GET recommendations/`, `GET library/`, `POST {id}/activity/` | Recommendation coverage, account library and owned activity on shared resource with `action` of `save`, `unsave`, `start` or `complete`. |
| `resources/`, `jobs/` | `POST search/`, `GET search/{request_id}/` | Personal subscriptions and polling. 202 when queued, 200 if covered or on successful status read, 404 for inaccessible requests, 409 onboarding/profile conflict, 429 capacity limit as applicable. |
| `jobs/` | `GET /`, `GET recommendations/`, `GET {id}/` | Paginated catalog and role suggestions, with authenticated and onboarding checks. Use the documented filters. Job detail can return 404. |
| `/ats-api/` | `GET health`, `POST import-cv`, `POST score-cv` | Separate proxy to the external ATS API. POST multipart `file` with consent. Client expects a `cv` object or numeric `score` respectively and maps partial or provider failures. |
| Outside versioned API | `/admin/`, `GET /api/schema/`, `GET /api/docs/` | Django staff admin. OpenAPI and Swagger are registered under non-production settings. Check production origin routing before accessing admin. |

Frontend entry points are `/`, `/login`, `/signup`, `/forgot-password` and `/reset-password`. Protected routes include `/onboarding`, `/dashboard`, `/learning`, `/assessments`, `/jobs`, `/resume` and `/profile`. Authenticated visits to the root resolve to the appropriate workspace, and protected links resolve after session and onboarding checks. [Routes](frontend/src/App.jsx)

### Authentication, refresh and logout sequence

```mermaid
sequenceDiagram
    actor S as Student
    participant UI as React
    participant API as Django auth
    participant DB as User and JWT state
    S->>UI: Sign in
    UI->>API: GET csrf
    API-->>UI: CSRF cookie and masked token
    UI->>API: POST login with CSRF token
    API->>DB: Validate active account and password
    API-->>UI: Access token and HttpOnly refresh cookie
    Note over UI: Keep access token in memory
    S->>UI: Reload or reach access expiry
    UI->>API: GET csrf then POST token/refresh
    API->>DB: Validate and blacklist the used refresh token
    API-->>UI: New access token and rotated refresh cookie
    UI->>API: GET me and onboarding profile
    API-->>UI: Verified session and route eligibility
    S->>UI: Sign out
    UI->>API: POST logout with access token and CSRF
    API->>DB: Blacklist active refresh token
    API-->>UI: Clear refresh cookie
    Note over UI: Clear in-memory auth and account-scoped caches
```

## Local setup and deployment

### Local development

Use Node and Python versions compatible with the manifests, plus an approved development PostgreSQL database that supports TLS. Work from a copy of the repository. Keep credentials in ignored environment files or the process environment.

From the repository root in PowerShell:

```powershell
Set-Location -LiteralPath backend
if (!(Test-Path -LiteralPath .venv)) { python -m venv .venv }
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
if (!(Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

Populate `backend/.env` with fresh independent Django and JWT secrets and the approved development database URL. Use consistent local hostnames for the SPA and API. This example shows development values and placeholders only.

```dotenv
DJANGO_SECRET_KEY=<strong-random-django-key>
JWT_SIGNING_KEY=<independent-strong-random-key-at-least-64-characters>
DATABASE_URL=postgresql://<dev-user>:<encoded-password>@<dev-host>:5432/<dev-db>?sslmode=require
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CORS_ALLOWED_ORIGINS=http://localhost:5173
DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:5173
FRONTEND_BASE_URL=http://localhost:5173
EMAIL_BACKEND=django.core.mail.backends.dummy.EmailBackend
```

Django enforces a PostgreSQL URL with TLS. Use `sslmode=verify-full` with the appropriate trust configuration when server identity verification is required. `development` loads `backend/.env` and gives process variables precedence. The dummy email backend in this example lets the app start without sending email. To exercise recovery delivery locally, follow the [authorized Gmail REST setup](backend/AUTHENTICATION.md#gmail-api-setup).

After verifying the database is the intended development database, run from `backend/`:

```powershell
& '.\.venv\Scripts\python.exe' manage.py check
& '.\.venv\Scripts\python.exe' manage.py migrate
& '.\.venv\Scripts\python.exe' manage.py runserver localhost:8000
```

Open another PowerShell terminal in the repository root:

```powershell
Set-Location -LiteralPath frontend
if (!(Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
npm.cmd ci
npm.cmd run dev
```

Open the Vite URL, normally `http://localhost:5173`. The documented API base is `http://localhost:8000/api/v1`. Local liveness is at `/api/v1/health/` and Swagger is at `/api/docs/` on the backend. Run `npm.cmd run lint`, `npm.cmd run build` and, when checking formatting, `npm.cmd run format:check`. SQL connectivity and a successful migration are separate checks from liveness.

### Environment variables

Configuration names come from the [backend example](backend/.env.example), [frontend example](frontend/.env.example) and linked implementation. Provider features need their credentials only when used, except the production profile validates Gmail configuration at startup.

| Area | Names and expected configuration |
| --- | --- |
| Core backend | `DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `DATABASE_URL`, `DJANGO_DEBUG`, `DJANGO_LOG_LEVEL`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `FRONTEND_BASE_URL`. Production requires explicit host and HTTPS origin lists. |
| Cookies and HTTPS | `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_DOMAIN`, `CSRF_COOKIE_SAMESITE`, `CSRF_COOKIE_DOMAIN`, `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_TRUST_X_FORWARDED_PROTO`, `DJANGO_HSTS_SECONDS`. Production forces secure cookies. Use the staff-approved ingress settings. |
| Origin protection | `BACKEND_ORIGIN_PROTECTION_ENABLED` and server-only `BACKEND_ORIGIN_SECRET`. Configure the shared value on Render and the Vercel route transformation as documented. |
| Gmail REST | `EMAIL_BACKEND=common.gmail.EmailBackend`, `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, `EMAIL_HOST_USER` and `DEFAULT_FROM_EMAIL`. `EMAIL_TIMEOUT` defaults to ten seconds and `PASSWORD_RESET_TIMEOUT` defaults to 900 seconds. |
| S3 | `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_REGION_NAME`, `AWS_S3_USER_DOCUMENTS_PREFIX` and AWS credentials through the standard boto3 chain, such as `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` for a scoped development identity. A shared storage helper also defines `AWS_S3_LEARNING_RESOURCES_PREFIX`. The current learning collection stores its catalog in PostgreSQL. |
| OpenRouter | `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`, `OPENROUTER_TIMEOUT_SECONDS`, `OPENROUTER_MAX_RETRIES`, `OPENROUTER_MAX_OUTPUT_TOKENS` |
| Assessments and roadmap | `ASSESSMENT_TIMEZONE`, `ASSESSMENT_DAILY_LIMIT`, `ASSESSMENT_EXPIRY_MINUTES`, `ASSESSMENT_GENERATION_TIMEOUT_SECONDS`, `ASSESSMENT_MAX_GENERATION_ATTEMPTS`, `ROADMAP_GENERATION_TIMEOUT_SECONDS`, `ROADMAP_MAX_GENERATION_ATTEMPTS`, `ROADMAP_SKILL_TARGET_PERCENT`, `ROADMAP_COMPLETION_MIN_ACCURACY` |
| Learning | `APIFY_API_TOKEN`, `APIFY_ACTOR_ID`, `APIFY_COUNTRY_CODE`, `APIFY_LANGUAGE_CODE`, `APIFY_ACTOR_TIMEOUT_SECONDS`, `APIFY_MAX_RESULTS_PER_QUERY`, `APIFY_MAX_CHARGE_USD`, `LEARNING_RESOURCE_MIN_VIDEOS`, `LEARNING_RESOURCE_MIN_COURSES`, `LEARNING_RESOURCE_MAX_QUERIES`, `LEARNING_RESOURCE_SEARCH_USER_LIMIT`, `LEARNING_RESOURCE_SEARCH_GLOBAL_LIMIT`, `LEARNING_TOPIC_MAX_AI_CALLS`, `LEARNING_TOPIC_TIMEOUT_SECONDS`, `LEARNING_TOPIC_TTL_DAYS` |
| Jobs | `APIFY_JOBS_ACTOR_ID`, `JOB_PLATFORMS`, `JOB_SEARCH_COUNTRY`, `JOB_SEARCH_LOCATION`, `JOB_RESULTS_PER_SEARCH`, `JOB_MAX_QUERIES`, `JOB_MAX_RESULTS_PER_ROLE`, `JOB_MIN_FRESH_RESULTS`, `JOB_FRESHNESS_HOURS`, `JOB_MAX_CHARGE_USD`, `JOB_TIMEOUT_SECONDS`, `JOB_SEARCH_USER_LIMIT`, `JOB_SEARCH_GLOBAL_LIMIT` |
| Frontend public values | `VITE_API_BASE_URL` is the local full URL or `/api/v1` on Vercel. `VITE_ATS_API_BASE_URL` uses `/ats-api`, and `VITE_ATS_UPLOADS_ENABLED` defaults off. Treat all `VITE_` variables as public build-time values. |

### Deployment and operation

- **Vercel** uses `frontend/` and the Vite build with `dist/` output. [Routing configuration](frontend/vercel.json) includes the SPA fallback, primary API proxy, and narrowly scoped ATS proxy. Set the API base to `/api/v1`. Apply origin protection only after validating both ends of the proxy. ATS upload enablement requires provider permission, privacy review and proxy isolation verification.
- **Render** uses `backend/`. The deployment guide specifies `pip install -r requirements.txt && python manage.py collectstatic --noinput` and `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`. [Gunicorn configuration](backend/gunicorn.conf.py) specifies 120 seconds. Apply migrations as a separate approved release step. Production loads process environment, restricts origins/hosts, serves static assets with WhiteNoise and validates Gmail settings. [Render runbook](backend/DEPLOYMENT.md)
- **Neon and S3** are the documented database and document-storage targets. Connect to the intended database or branch and review runtime, migration, administrative and storage permissions separately. Review S3 public-access block, bucket policy, lifecycle and scoped IAM on the target account. [Storage guide](backend/DATASET_STORAGE.md)
- **GitHub Actions** declares daily learning refresh at 00:30 UTC (06:00 IST), plus a manual dry-run option. It executes against configured data services and processes learning requests in a separate command. Jobs supports management commands and in-process background collection when configured. A separate durable worker, Redis/Celery, and additional server infrastructure are future decisions. [Learning refresh workflow](.github/workflows/daily-learning-refresh.yml) · [Jobs operation](backend/JOB_OPPORTUNITIES.md)

For deployment checks and operational troubleshooting, see the [Render runbook](backend/DEPLOYMENT.md) and [authentication guide](backend/AUTHENTICATION.md).

### Install Maverick Skills

Use **Install App** in the site footer or the student sidebar. Confirm the browser prompt when offered. On iPhone or iPad, open the site in Safari and use **Share → Add to Home Screen**. If Safari offers **Open as Web App**, enable it. On macOS Safari, use **File → Add to Dock**. The installed app opens at `/`, where the existing session and onboarding checks decide the destination.

To check installability locally, build with `VITE_API_BASE_URL=/api/v1`, run `npm run preview` in `frontend/`, and open the localhost URL in Chromium. Check **Application → Manifest** and **Service workers** in DevTools. Vite development mode leaves the service worker off. Local auth testing on a production preview needs a same-origin API proxy.

The service worker provides a generic offline page for failed page navigations. It uses the network for current pages, leaves API and ATS requests to the browser, and stores no responses in Cache Storage. Worker updates wait until the existing controlled windows close. Vercel serves the manifest, worker and icons as static files before applying its SPA fallback.

## Security Architecture & Verified Protections

Backend regression links in this section point to the recorded review revision. The backend test source files were subsequently removed from the working tree.

### Security Overview

The browser presents the student workspace. Django verifies identity, permissions, and ownership for each protected operation. PostgreSQL stores account, assessment, and roadmap data behind the Django service. Private resume and certificate uploads use AWS S3. The backend keeps provider credentials server-side, validates AI-generated assessment content, and controls which answers and scores reach the student. [API settings](backend/config/settings/base.py) · [Document API](backend/apps/onboarding/document_views.py) · [Assessment generation](backend/apps/assessments/generation.py)

#### Defense in depth

| Area | Repository evidence |
| --- | --- |
| Identity and session | Django uses PBKDF2 by default. New student passwords require 8 to 128 characters with uppercase, lowercase, a digit, and a special character. Django also checks common passwords, entirely numeric passwords, and similarity to account attributes. Django admin requires staff access. JWT uses a separate HS256 signing key, 10-minute access tokens and 7-day refresh tokens. Access stays in JS memory; the refresh cookie is HttpOnly, host-only by default and scoped to `/api/v1/auth/`. Refresh rotates and blacklists the previous token. Logout clears the cookie and blacklists the current refresh where present. The signed access token has its own expiry. [Password policy](backend/AUTHENTICATION.md#password-requirements) · [Auth views](backend/apps/accounts/views.py) |
| CSRF and origins | Login, refresh, recovery, reset and logout enforce CSRF. The app obtains a masked token from the CSRF endpoint and sends it in the header. Production forces Secure cookies and HttpOnly CSRF/session cookies. SameSite defaults to None in production for CSRF and refresh, with a same-origin route on Vercel and explicit trusted origins. Development refresh defaults to Lax. [Production settings](backend/config/settings/production.py) |
| HTTPS and boundaries | The runbook describes public HTTPS at the hosting edge. Django supports verified forwarded-scheme trust, optional redirect and configured HSTS (default zero). Frame denial, nosniff and strict-origin referrer settings are defined. When enabled, origin protection requires a shared header on Render, with an exact health-read exception. The Vercel route overwrites that request header and strips it in responses. These are application-layer controls. [Origin middleware](backend/common/origin_protection.py) · [Vercel routes](frontend/vercel.json) |
| Object isolation and validation | Owned queries use the authenticated user and serializers allowlist writeable fields. Private uploads verify byte size, extension/content structure and safe filenames. Resume supports PDF/DOCX and certificates support PDF and allowed image formats. Each file is capped at 5 MiB. Certificates are limited to five per request and 25 per student. Storage generates object keys, sets SHA-256 checksums and AES256 at upload, and returns a 300-second S3v4 attachment URL only after an ownership check. [Validation](backend/apps/onboarding/documents.py) · [Storage](backend/apps/onboarding/storage.py) |
| Injection and untrusted content | ORM filter and write values use Django parameterization. JSON schemas, allowlists and domain validators constrain both user and model data. Model output proposes content. Django owns scoring, writes and permissions. The external-provider clients use configured or fixed HTTPS endpoints, bound responses and restrict redirects. Jobs use a safe Markdown element allowlist, disabled raw HTML, safe link protocols and no embedded tracking images. The optional ATS accepts a selected document through a dedicated proxy route. [SQL prevention standard](https://docs.djangoproject.com/en/5.2/topics/security/#sql-injection-protection) · [Job rendering](frontend/src/components/jobs/JobDescription.jsx) · [AI client](backend/apps/ai_engine/openrouter.py) |
| Rate and capacity | Base DRF scopes are 60/minute anonymous and 120/minute authenticated where applied. Auth scopes are registration 5/hour, login 10/minute and refresh 30/hour. Recovery request is 10/hour per observed connection peer and 3/hour per normalized email keyed by HMAC. Reset is 10/hour per peer. Upload 30/hour, assessment generation 10/hour, answer 300/hour, bulk submit 60/hour, and roadmap creation 10/hour are separate scopes where applied. Assessment quota is separately enforced in PostgreSQL. The default cache maintains request counters per application worker. [Rates](backend/config/settings/base.py) · [Recovery throttle](backend/apps/accounts/password_recovery.py) · [Operations](backend/DEPLOYMENT.md) |
| Concurrency and resilience | Per-student or per-role generation leases, row locks, transaction commits and uniqueness constraints coordinate attempts, growth, checkpoint advancement and collection. Provider clients have bounded time, output and retry budgets. Learning/job subscription limits prevent one user or queue from creating unlimited scheduled work. Gmail avoids automatically replaying an uncertain send. |
| Secrets, privacy and logs | Trackable environment examples give placeholders and public defaults. Keep live secrets and uploads out of Git. Diagnostics use status, category, elapsed time and request ID. The recovery path records stages while omitting addresses, tokens, links and raw Google responses. Ask for user consent before ATS transfer, and confirm retention and access policies with the applicable provider and deployment owners. [Git ignore rules](.gitignore) · [Recovery diagnostics](backend/common/recovery_diagnostics.py) |

#### Trust boundaries and private-file access

```mermaid
flowchart LR
    subgraph Client["Browser boundary"]
        B["Student browser"]
    end
    subgraph Edge["Public hosting boundary"]
        V["Vercel route and HTTPS"]
    end
    subgraph App["Application boundary"]
        D["Django: authenticate, validate ownership"]
        DB[("PostgreSQL: owned file metadata")]
    end
    subgraph Provider["Provider boundary"]
        S3[("Private S3 objects")]
        ATS["External ATS"]
    end
    B -->|"1 Upload or request owned download"| V
    V -->|"2 API request and server-side origin assertion"| D
    D <-->|"3 Check or persist owner metadata"| DB
    D -->|"4 Store encrypted object or sign owned key"| S3
    D -->|"5 Return short-lived download authorization"| V
    V --> B
    B -->|"6 Use signed URL for the attachment"| S3
    B -->|"Separate consented ATS request"| V
    V -->|"Isolated ATS proxy with Maverick credentials removed"| ATS
```

### Security Achievement Summary

| Evidence | Verified result |
| --- | --- |
| General Django suite | **126 Django tests passed** on disposable PostgreSQL at audit revision `482e073`. This total covers application behavior and security regressions. [Audit results](docs/security/SQL_INJECTION_AUDIT.md#findings-and-verification) |
| SQL injection review coverage | **26 versioned API paths** and **60 request fields and selector slots** reviewed on the audited revision. The audit counts each path once and counts reused input slots according to its documented rules. [Coverage and counting](docs/security/SQL_INJECTION_AUDIT.md#coverage-and-counting) |
| SQL injection findings | **Zero confirmed SQL injection vulnerabilities** within the audited scope. Runtime regressions exercised bound query values, ownership, and rollback behavior. [Audit findings](docs/security/SQL_INJECTION_AUDIT.md#findings-and-verification) |
| Focused API and integration suite | **20 local tests passed** at `d96daac` across liveness, CORS, ingress checks, CSRF, and Gmail OAuth and message handling with mocked provider responses. [API tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/api/tests.py) · [Origin tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/common/test_origin_protection.py) · [Gmail tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/common/test_gmail.py) |

These results describe separate runs and scopes. The regression table also draws on the documented database connection checks and the local assessment walkthrough with disposable PostgreSQL and a mocked AI provider. [Foundation evidence](docs/security/SECURITY_CHECKLIST.md#postgresql-configuration-evidence)

### Successfully Verified Security Features

| Security Feature | Threat Prevented | Verification Explanation | Status |
| --- | --- | --- | --- |
| Password hashing and verification | Plaintext password storage and sign-in using an incorrect password | Registration stored a Django password hash. Authentication accepted the matching password and returned HTTP 401 for an incorrect one. Django's password hashing and verification APIs enforce this boundary. [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) · [SQL audit](docs/security/SQL_INJECTION_AUDIT.md#findings-and-verification) | **✅ PASSED** |
| JWT signature, expiry, and token type | Authentication using altered, expired, or inappropriate credentials | The current-user route returned HTTP 401 for tampered or expired access tokens and for a refresh token supplied as a Bearer credential. Simple JWT checks the token signature, claims, expiry, and permitted type. [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) | **✅ PASSED** |
| Refresh rotation and logout revocation | Continued use of a captured refresh credential after rotation or logout | Refresh issued a new cookie and blacklisted the prior token. Replaying that token returned HTTP 401. Logout blacklisted the current refresh token and expired its cookie. [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) | **✅ PASSED** |
| Refresh-cookie protections | Script access to the refresh cookie or cookie exposure outside its intended transport and path | HTTPS test requests verified the `Secure` and `HttpOnly` flags, SameSite behavior, and the restricted authentication cookie path. Django applies these attributes when issuing the refresh cookie. [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) | **✅ PASSED** |
| Backend origin verification | Requests reaching protected routes without the configured proxy assertion | With origin protection enabled in the test, missing or incorrect assertions returned HTTP 403 before reaching the protected route. The middleware allowed the designated liveness reads and removed the credential before forwarding requests. [Origin tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/common/test_origin_protection.py) | **✅ PASSED** |
| Independent API authentication | Anonymous reads of private account data after ingress verification | A trusted-origin request to the current-user API without an access token still returned HTTP 401. An authenticated current-user response exposed only the explicitly serialized account fields. [Origin tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/common/test_origin_protection.py) · [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) | **✅ PASSED** |
| Student profile and document isolation | Cross-student reads, updates, deletion, or certificate downloads | Profile requests stayed scoped to their authenticated owner. Foreign certificate IDs returned HTTP 404 on the delete and download paths because the API looks up the identifier and owner together. [Profile tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/onboarding/tests.py) · [Document tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/onboarding/test_documents.py) | **✅ PASSED** |
| CSRF validation | Cross-site requests targeting cookie-backed authentication operations | The verified proxy assertion still left Django's CSRF check in effect. A recovery POST without the CSRF token returned HTTP 403, and the token endpoint issued the cookie and masked token. [Origin tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/common/test_origin_protection.py) | **✅ PASSED** |
| Credentialed CORS allowlist | Browser access to protected cross-origin responses from an unapproved site | An approved origin received the expected preflight and credential headers. The unapproved origin received neither the origin approval nor the credential approval header in the test. [API tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/api/tests.py) · [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) | **✅ PASSED** |
| Password recovery and registration throttles | Repeated account and recovery requests exceeding their configured limits | The local suite received HTTP 429 and `Retry-After` at the tested thresholds. The recovery peer counter stayed consistent when forwarding headers changed, and email and IP scopes were applied separately. [Throttle tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/test_throttle_diagnostics.py) | **✅ PASSED** |
| Write-field and filter validation | Client-controlled changes to privileged fields and unsupported selectors | Registration and profile serializers rejected unexpected privilege or ownership fields. The SQL audit regressions verified bounded filters and accepted pagination values through the serializers. [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) · [Profile tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/onboarding/tests.py) · [SQL audit](docs/security/SQL_INJECTION_AUDIT.md#findings-and-verification) | **✅ PASSED** |
| ORM query parameterization | User or provider data changing SQL statement structure | Audit fixtures compared SQL templates and bound parameters. Quoted identity text still required a matching password, and stored provider text stayed a query value when reused in jobs searches. Fixed ORM lookups kept values separate from SQL structure. [SQL audit](docs/security/SQL_INJECTION_AUDIT.md#findings-and-verification) | **✅ PASSED** |
| PostgreSQL connection settings | Unencrypted client connections and disclosure through invalid configuration | Offline checks rejected weaker TLS modes and returned sanitized errors for malformed connection settings. A read-only development check confirmed TLS on the Django client-to-pooler connection. [Database evidence](docs/security/SECURITY_CHECKLIST.md#postgresql-configuration-evidence) | **✅ PASSED** |
| Document validation and download authorization | Confusing or oversized uploads and unauthorized file retrieval | Local tests accepted valid resume and certificate formats and rejected malformed or oversized inputs. Owner-scoped download tests checked temporary link issuance through mocked storage. Application authorization precedes the S3 signing operation. [Document tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/onboarding/test_documents.py) · [File validation](backend/apps/onboarding/documents.py) | **✅ PASSED** |
| Document replacement integrity | Losing the existing resume or leaving an incomplete replacement when a write fails | An injected persistence error produced a generic HTTP 500, retained the earlier resume, and triggered cleanup of the newly uploaded object. The replacement flow combines transaction boundaries with storage cleanup. [SQL audit](docs/security/SQL_INJECTION_AUDIT.md#findings-and-verification) · [Document tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/onboarding/test_documents.py) | **✅ PASSED** |
| Recovery credential and response handling | Exposing OAuth credentials, raw provider responses, or unintentionally repeating a send | Mocked Google calls verified OAuth exchange, token reuse, sanitized errors, and a single send attempt when Gmail rejected or timed out on delivery. The backend keeps provider error details out of the public response. [Gmail tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/common/test_gmail.py) | **✅ PASSED** |
| Assessment answer confidentiality and scoring | Obtaining unanswered keys early or substituting a client-supplied score | The local walkthrough inspected generation and resume responses. Answer details appeared only for submitted questions. The server scored nine correct answers as 90% and returned the persisted result and qualifying-day progress. The serializer controls answer visibility, and Django computes the score from stored answers. [Assessment serializers](backend/apps/assessments/serializers.py) · [Scoring service](backend/apps/assessments/scoring.py) | **✅ PASSED** |

### Direct Database Access Protection

```mermaid
flowchart TD
    A[External User] --> B[Neon Database Endpoint]
    B --> C{Network Access Permitted?}
    C -->|No| D[Connection Blocked]
    C -->|Yes| E{Database Authentication Valid?}
    E -->|No| F[Connection Rejected]
    E -->|Yes| G{Database Role Authorized?}
    G -->|No| H[Operation Denied]
    G -->|Yes| I[Permitted Database Operations]

    J[Authorized Django Backend] --> K[Server-side Credentials]
    K --> L[Encrypted Database Connection]
    L --> B

    classDef danger fill:#B91C1C,color:#FFFFFF,stroke:#991B1B
    classDef success fill:#15803D,color:#FFFFFF,stroke:#166534
    classDef warning fill:#B45309,color:#FFFFFF,stroke:#92400E

    class D,F,H danger
    class J,K,L success
    class I warning
```

A database hostname identifies the service endpoint. A connecting client must still pass any applicable network policy and authenticate as a PostgreSQL role. The required credentials are kept in the confidential server-side connection configuration. Missing or invalid credentials are rejected. PostgreSQL then checks the authenticated role’s database and object privileges for each operation. A compromised credential that remains valid can authenticate with that role’s privileges. The network decision in the diagram represents whichever policy applies at deployment. [PostgreSQL client authentication](https://www.postgresql.org/docs/current/client-authentication.html) · [PostgreSQL privileges](https://www.postgresql.org/docs/current/ddl-priv.html)

Django reads `DATABASE_URL` from server-side configuration and connects through Psycopg. Settings accept TLS-required modes `require`, `verify-ca`, and `verify-full`. TLS encrypts traffic on the client connection, and `verify-full` additionally checks the server certificate against a trusted CA and verifies the hostname. The development verification confirmed the Django-to-Neon-pooler connection. The foundation report tracks the pooler-to-database leg and deployment role grants separately. [Django settings](backend/config/settings/base.py) · [PostgreSQL TLS](https://www.postgresql.org/docs/current/libpq-ssl.html) · [Foundation database evidence](docs/security/SECURITY_CHECKLIST.md#postgresql-configuration-evidence)

### Unauthorized Direct Backend API Access Protection

```mermaid
flowchart TD
    A[External User] --> B[Direct Backend API Request]
    B --> C[Django REST Framework]
    C --> D{Protected Endpoint?}
    D -->|No| E[Permitted Public Response]
    D -->|Yes| F{Valid Authentication?}
    F -->|No| G[Reject Request]
    F -->|Yes| H{Authorized Operation?}
    H -->|No| I[Access Denied]
    H -->|Yes| J[Input Validation]
    J --> K[Business Logic]
    K --> L[Django ORM]
    L --> M[(Neon PostgreSQL)]
    M --> N[Authorized Response]

    classDef danger fill:#B91C1C,color:#FFFFFF,stroke:#991B1B
    classDef success fill:#15803D,color:#FFFFFF,stroke:#166534

    class G,I danger
    class N success
```

The diagram shows requests that reach Django REST Framework. When the optional origin middleware is enabled, it can reject a direct request earlier with **HTTP 403** for a missing or incorrect proxy assertion. The local origin tests verified this response and the exact public liveness exception. Public endpoints use their own checks, such as CSRF or throttling where applicable. [Origin middleware](backend/common/origin_protection.py) · [Origin tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/common/test_origin_protection.py)

The backend applies the same authentication and authorization rules to requests from React and to direct calls. Simple JWT rejects missing, invalid, or expired access credentials on the tested protected route with **HTTP 401**. Permission or CSRF rejection can produce **HTTP 403**. Owned lookups use the authenticated student together with the object ID, and certificate and assessment lookups return **HTTP 404** when no accessible record matches. [Django REST Framework authentication](https://www.django-rest-framework.org/api-guide/authentication/) · [Account tests](https://github.com/tripathy005/maverick-AI-Career---Skill-Gap-Roadmap-Builder/blob/d536cfd9fda65eb87cf33f5f644b2c9d43e6e4a8/backend/apps/accounts/tests.py) · [Document views](backend/apps/onboarding/document_views.py) · [Assessment views](backend/apps/assessments/views.py)

Serializers validate the request before authorized writes. Django applies the pertinent service rules and uses ORM-bound values for database operations. The API returns fields selected by its response contract, including the appropriate answer visibility for the student's assessment. [Onboarding serializers](backend/apps/onboarding/serializers.py) · [Assessment serializers](backend/apps/assessments/serializers.py) · [SQL audit](docs/security/SQL_INJECTION_AUDIT.md)

### Security Achievement Explanation

The verified controls work together. Credential checks and refresh token rotation protect sessions. Server-side ownership checks protect private student profiles, certificates, and resumes. Bound query parameters and transactional updates protect record integrity, and the verified client-to-pooler TLS connection protects data in transit on that leg. In the assessment walkthrough, Django controlled answer visibility and derived scores from persisted answers. These results establish specific protections within the environments and workflows described above.

## Verification and repository guide

| Check | Recorded result |
| --- | --- |
| `npm.cmd run lint` in `frontend/` | Passed |
| `npm.cmd run build -- --configLoader native --outDir <temporary-directory>` with `VITE_API_BASE_URL=/api/v1` | Passed |
| `python manage.py check` in `backend/` with synthetic development settings | Passed |
| `python manage.py test api.tests common.test_gmail common.test_origin_protection -v 1` | Passed. See the [focused API and integration result](#security-achievement-summary). |
| README validation | Verified Markdown fences, relative links, anchors, the logo, and Mermaid diagram structure. |
| Django route and model inspection | Verified 41 versioned API paths and methods, three admin/schema routes, 51 ER relationships, and 96 model fields against Django metadata. |
| `git diff --check -- README.md` and repository status review | Passed |

Useful local commands also include `npm.cmd run preview` to inspect a frontend build and `npm.cmd audit` for the JavaScript dependency audit. Run the full Django test suite only with an approved disposable PostgreSQL test setup. Check `manage.py check --deploy` using the intended production configuration before release. The foundation and SQL audit reports record previous checks separately. [Foundation verification](docs/PROJECT_SETUP_STATUS.md)

```text
.
├── frontend/                 React SPA, Vite, npm lock and routing
│   ├── public/               Brand assets
│   └── src/                  Routes, components, features, hooks and API clients
├── backend/                  Django API, WSGI and pinned Python dependencies
│   ├── api/                  Health and API exception handling
│   ├── apps/                 Accounts, onboarding, assessments, roadmaps, resources and jobs
│   ├── common/               Gmail, storage and request/security helpers
│   └── config/settings/      Development, production and job profiles
├── docs/                     Setup, profile integration and security evidence
├── skills/                   Repository development and security review guidance
└── .github/workflows/        Scheduled learning resource refresh
```

Follow on-topic feature branches, meaningful milestone commits, reviewed pull requests and individual authorship. This audit used the checked-out branch. See the [agent guide](agent.md), [development skill](skills/SKILL.md), [API guide](backend/API_DOCUMENTATION.md), [deployment runbook](backend/DEPLOYMENT.md) and [security policy](security.md).
