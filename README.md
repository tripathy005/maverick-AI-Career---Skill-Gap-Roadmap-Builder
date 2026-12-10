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
| `backend/` | Django settings profiles, API liveness, empty modular apps, and pinned Python dependencies |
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

## Run the backend locally

The backend uses Python 3.14.3, Django 5.2.20 LTS, Django REST Framework 3.18.3, and django-cors-headers 4.9.0. Open PowerShell in `backend` and create the virtual environment if needed.

```powershell
if (!(Test-Path -LiteralPath .venv)) { python -m venv .venv }
$backendPython = '.\.venv\Scripts\python.exe'
& $backendPython -m pip install -r requirements.txt
$env:DJANGO_SECRET_KEY = & $backendPython -c "import secrets; print(secrets.token_urlsafe(64))"
$env:DJANGO_DEBUG = 'True'
$env:DJANGO_ALLOWED_HOSTS = 'localhost,127.0.0.1'
$env:DJANGO_CORS_ALLOWED_ORIGINS = 'http://localhost:5173,http://127.0.0.1:5173'
& $backendPython manage.py check
& $backendPython manage.py runserver 127.0.0.1:8000 --noreload
```

The API base URL is `http://127.0.0.1:8000/api/v1`. Open `http://127.0.0.1:8000/api/v1/health/` to check application liveness. Stop the development server with Ctrl+C. The health endpoint checks application liveness only. The environment variables above apply to the current PowerShell session and take precedence over `backend/.env`.

Set `DJANGO_CORS_ALLOWED_ORIGINS` to a comma-separated list of explicit frontend origins. The default list is empty, and credentialed cross-origin requests are disabled. Session authentication is provisional. The API accepts JSON by default. Future upload endpoints require their own parsers. DRF throttling alone is insufficient against brute-force attacks and DDoS. Production rate limits and shared caching are pending.

Run the database-independent tests from `backend` in the same session.

```powershell
.\.venv\Scripts\python.exe manage.py test api
```

The secret key must be a strong random value. Debug mode defaults to false. For local development, enable debug explicitly and supply the loopback hosts shown above. Initial PostgreSQL migrations are pending the custom user model. The server may report unapplied built-in migrations.

### Django settings profiles

`manage.py` defaults to development. ASGI and WSGI default to production. Select a profile explicitly in PowerShell when needed.

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.development"
```

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.production"
```

Development loads `backend/.env` from an explicit path. Process variables take precedence. Set `DJANGO_CSRF_TRUSTED_ORIGINS` only for explicit origins that need to submit CSRF-protected requests. `DJANGO_LOG_LEVEL` defaults to `INFO`. Keep backend secrets out of `VITE_` variables because Vite exposes them to the browser.

Production uses process-injected values for `DJANGO_SECRET_KEY`, `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CORS_ALLOWED_ORIGINS`, and `DJANGO_CSRF_TRUSTED_ORIGINS`. Use separate deployment credentials and a separate PostgreSQL database or branch. Production refuses missing hosts and origins and requires HTTPS origins. Django redirects HTTP to HTTPS, uses secure cookies, and writes metadata-only logs to the console.

Run `manage.py check --deploy --settings=config.settings.production` with safe verification configuration before deployment. Once HTTPS is verified end to end, set `DJANGO_HSTS_SECONDS` to an approved duration. Verify that the hosting proxy overwrites any forwarded protocol header before configuring Django to trust it, and test for redirect loops. HSTS subdomains and preload require separate approval.

Static files have a dedicated ignored `backend/staticfiles/` destination. Verify static serving with the chosen host. Uploaded media requires private access in a future phase. Plan separate CSP policies for React and Django admin, validate them in report-only mode, then enable enforcement after testing. Administrative audit logs, suspicious-activity monitoring, and production rate limiting remain future work.

Django retains PBKDF2 hashing and its standard password validators with a 12-character minimum. Argon2id is planned for the authentication phase.

### Configure Neon PostgreSQL

PostgreSQL is the primary database for this project, with Neon as the intended hosted provider. The pinned backend requirements include Psycopg 3 and its binary package for connectivity, python-dotenv for local settings, and dj-database-url for parsing connection URLs.

If `backend/.env` is missing, copy [the environment example](backend/.env.example) to that path. In Neon, use **Connect** to copy the development database connection string, then paste it into `DATABASE_URL` in `backend/.env`. Keep that file private and out of Git. The example uses `sslmode=require` as the TLS minimum. Prefer `sslmode=verify-full` with a trusted CA configuration to verify the server identity. Address certificate errors by fixing trust or hostname configuration.

Django requires `DATABASE_URL` and uses PostgreSQL as its sole database. It keeps connections for the current request only and applies a 10-second connection timeout. Use the direct development connection for initial setup and future migrations. A pooled connection passes through Neon's transaction pooler and can serve more concurrent clients. Evaluate pooling against the deployed workload before using it in production.

After confirming the target is an approved development database, run this read-only check from `backend`.

```powershell
@'
import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

import django
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError, connection

database = None
try:
    django.setup()
    database = connection
    with database.cursor() as cursor:
        cursor.execute("SELECT 1")
        if cursor.fetchone() != (1,):
            raise RuntimeError("Unexpected connectivity response")
    if not database.connection.pgconn.ssl_in_use:
        raise RuntimeError("Client TLS is inactive")
    print("PostgreSQL SELECT 1 succeeded with client TLS.")
except (DatabaseError, ImproperlyConfigured, RuntimeError):
    raise SystemExit("Verification failed. Check the development URL, credentials, network, and TLS configuration.") from None
finally:
    if database is not None:
        database.close()
'@ | .\.venv\Scripts\python.exe -
```

Plan separate database roles for runtime access, migrations, and administration. Grant the runtime role only the schema and data permissions the application needs. Reserve schema changes for the migration role and ownership, role management, and recovery for the administration role.

## Development progress

The frontend verification screen and backend foundation are available. Django registers eight empty app scaffolds in `backend/apps/`: accounts, careers, skills, assessments, roadmaps, projects, progress, and ai_engine. The shared `common` package is reserved for reusable code.

Design the custom user model before the first database migration. Subsequent development covers authentication, career and skill data, assessments, AI roadmaps, project recommendations, progress, and private storage. Hosting is pending. AWS Amplify is a candidate for the frontend, and Django needs compatible Python hosting.

Use feature branches and reviewed pull requests for team work. Group changes in meaningful milestone commits and preserve individual authorship. Staging, committing, and pushing require explicit authorization.

- [Repository instructions](AGENTS.md)
- [Master development skill](skills/SKILL.md)
- [55-point security checklist](docs/security/SECURITY_CHECKLIST.md)
- [Security policy](SECURITY.md)
- [Foundation verification status](docs/PROJECT_SETUP_STATUS.md)

## Team contributions

| Team member | Contributions |
|---|---|
| Name and GitHub handle pending | Commit and pull request links pending |

Deployment URL pending.
