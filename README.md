# AI Career & Skill Gap Roadmap Builder

Mavericks is building a career planning application for students, early-career developers and career changers. It will compare a learner's skills with a target role and turn the gaps into a weekly learning plan.

## Planned features

- Secure accounts, role selection and skill assessments
- Skill gap analysis, weekly roadmaps, mini-projects and learning resources
- Progress tracking, readiness analytics and optional resume analysis

## Technology and planned architecture

React with JavaScript and JSX, Vite, Tailwind CSS, React Router, Axios, Lucide, Recharts, React Hook Form, Zod, and TanStack React Query form the frontend. The planned backend uses Django REST Framework, PostgreSQL, server-side Google Gemini and private AWS S3. The team collaborates using Git and GitHub.

```mermaid
flowchart LR
    React["React frontend"] --> Django["Django REST API"]
    Django --> PostgreSQL
    Django --> Gemini["Google Gemini API"]
    Django --> S3["Private AWS S3"]
```

## Directory structure

| Path | Contents |
|---|---|
| `frontend/` | Vite application, source and npm lockfile |
| `backend/` | Reserved for Django |
| `docs/security/` | Checklist and threat model |
| `docs/screenshots/` | Reserved for application screenshots |
| `skills/` | Development and security review instructions |

## Run the frontend locally

Use Node.js 22.12+ or Node.js 20.19+ on the 20.x line, and npm.

```powershell
Set-Location -LiteralPath frontend
npm.cmd ci
npm.cmd run dev
```

Use `npm.cmd run lint`, `npm.cmd run build`, `npm.cmd run format:check`, and `npm.cmd audit` to verify changes. The only example environment value is the public API base URL in `frontend/.env.example`. The setup page makes no backend requests.

## Development progress

The frontend setup screen and documentation are available. Backend development, authentication, PostgreSQL configuration, Gemini integration, AWS S3 integration and deployment are pending.

- [Repository instructions](AGENTS.md)
- [Master development skill](skills/SKILL.md)
- [55-point security checklist](docs/security/SECURITY_CHECKLIST.md)
- [Security policy](SECURITY.md)

## Team contributions

| Team member | Contributions |
|---|---|
| Name and GitHub handle pending | Commit and pull request links pending |

Deployment URL pending.
