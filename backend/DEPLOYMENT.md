# Render deployment

The Maverick backend is deployed as a Render Web Service from the `main`
branch. Developers work on feature branches; approved changes are merged into
`main`, and Render redeploys automatically on commit.

## Render service configuration

- Root directory: `backend`
- Branch: `main`
- Auto-deploy: `On Commit`
- Build command:

  ```text
  pip install -r requirements.txt && python manage.py collectstatic --noinput
  ```

- Start command:

  ```text
  gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
  ```

  Gunicorn automatically loads `backend/gunicorn.conf.py`, which sets the worker
  timeout to 120 seconds. Assessment generation waits on the AI provider for up
  to `ASSESSMENT_GENERATION_TIMEOUT_SECONDS` (default 90), so gunicorn's default
  30-second timeout would kill those requests. Do not add a smaller `--timeout`
  flag to the start command, because command-line flags override the file.

- Health check path: `/api/v1/health/`

The WSGI module is `config.wsgi:application`. WhiteNoise serves the collected
admin and application static files in production. Development settings do not
enable WhiteNoise or the manifest storage backend.

## Required Render environment variables

Configure real values in Render's private environment settings. Never commit
secret values.

```text
DJANGO_SETTINGS_MODULE=config.settings.production
DJANGO_SECRET_KEY=<strong-production-secret>
JWT_SIGNING_KEY=<strong-random-jwt-key>
DATABASE_URL=<Neon-PostgreSQL-URL-with-TLS>
DJANGO_ALLOWED_HOSTS=<Render-hostname-or-approved-api-host>
DJANGO_CORS_ALLOWED_ORIGINS=<HTTPS-frontend-origin>
DJANGO_CSRF_TRUSTED_ORIGINS=<HTTPS-frontend-origin>
FRONTEND_BASE_URL=<HTTPS-frontend-origin>
DJANGO_SECURE_SSL_REDIRECT=false
DJANGO_TRUST_X_FORWARDED_PROTO=false
DJANGO_HSTS_SECONDS=0
DJANGO_LOG_LEVEL=INFO
AUTH_COOKIE_SAMESITE=None
CSRF_COOKIE_SAMESITE=None
EMAIL_BACKEND=common.gmail.EmailBackend
GMAIL_CLIENT_ID=<Google-OAuth-client-ID>
GMAIL_CLIENT_SECRET=<Google-OAuth-client-secret>
GMAIL_REFRESH_TOKEN=<sender-refresh-token>
EMAIL_HOST_USER=<authorized-Gmail-address>
DEFAULT_FROM_EMAIL=<sender-display-name-and-matching-address>
EMAIL_TIMEOUT=10
PASSWORD_RESET_TIMEOUT=900
AWS_ACCESS_KEY_ID=<uploads-IAM-user-access-key>
AWS_SECRET_ACCESS_KEY=<uploads-IAM-user-secret-key>
AWS_STORAGE_BUCKET_NAME=<private-bucket-name>
AWS_S3_REGION_NAME=<bucket-region>
AWS_S3_USER_DOCUMENTS_PREFIX=<uploads-prefix>
OPENROUTER_API_KEY=<OpenRouter-API-key>
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=meta/muse-ember-1.1:free
ASSESSMENT_TIMEZONE=Asia/Kolkata
```

Production settings force secure cookies. Keep CORS and CSRF origins explicit;
do not use wildcard origins with credentials. `DATABASE_URL` must point to the
approved production Neon database, not the development database.

## Configure AI providers

An existing OpenRouter deployment can keep its current settings. To activate DeepSeek first, set the following server-side values and retain the working `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, and `OPENROUTER_BASE_URL` for fallback.

```dotenv
AI_PRIMARY_PROVIDER=deepseek
AI_FALLBACK_PROVIDER=openrouter
DEEPSEEK_API_KEY=<your-private-DeepSeek-key>
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
```

- **Local.** Add the values to the ignored `backend/.env`. From `backend`, run `.\.venv\Scripts\python.exe manage.py check`, then restart Django with `.\.venv\Scripts\python.exe manage.py runserver`.
- **Render.** Open the existing Django service, select **Environment**, add the five values above, save, and redeploy the reviewed revision manually. Keep provider keys in the backend service only. At `DJANGO_LOG_LEVEL=INFO`, filter Render logs for `maverick.ai` and correlate assessment events using `X-Request-ID`.
- **Rollback.** Set `AI_PRIMARY_PROVIDER=openrouter` and `AI_FALLBACK_PROVIDER=none`, then restart the local service or redeploy the Render service. Existing models and published records remain readable.

DeepSeek bills input and output tokens. Account concurrency limits apply, and rate-limit responses may still affect generation. Use a funded account and check the current [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing/) and [provider limits](https://api-docs.deepseek.com/quick_start/rate_limit/). A live smoke test uses provider credits and requires approval. See the [fallback and timeout rules](ASSESSMENTS.md#ai-providers).

## Backend origin protection

The Render hostname is publicly reachable. In production, Django can require
proof that requests arrived through the Vercel rewrite before applying API
authentication, authorization, CSRF and throttling. Vercel overwrites the
incoming `X-Backend-Origin-Secret` header at request time and sends it only to
the pinned Render service. Django removes the header before dispatch. The
request transform leaves methods, query parameters, bodies and cookies on the
existing rewrite path. The separate ATS rewrite keeps its credential filtering.

### Rollout

1. Confirm that the Vercel project root is `frontend/`. Check deployment
   protection and firewall coverage for every alias and deployment URL that
   will receive the production secret. Limit the secret to Production. A Preview
   can test application compatibility with Render enforcement off.
2. Generate a new key locally from the repository root. This PowerShell command
   copies it to the clipboard without printing it. Use matching values on both
   platforms, then clear the clipboard and any clipboard history.

   ```powershell
   .\backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))" | Set-Clipboard
   ```

3. On Render, open the existing web service's **Environment** page. Set
   `BACKEND_ORIGIN_SECRET` and `BACKEND_ORIGIN_PROTECTION_ENABLED=false`. Keep
   the health check path `/api/v1/health/`. Release the Django changes with
   enforcement off. Coordinate with backend developers because changes merged
   into the configured deployment branch may release automatically.
4. On Vercel, open **Settings → Environment Variables**. Add
   `BACKEND_ORIGIN_SECRET` as a server-side Secret for Production.
   Keep `VITE_API_BASE_URL=/api/v1` and deploy the updated rewrite. Use the
   health probes below. The Vercel response must include
   `X-Backend-Origin-Verified: 1` even when the browser sends a deliberately
   incorrect header. The direct health response must lack that marker.
5. In the browser, use a designated test account to verify registration,
   login, refresh, logout, Gmail recovery and reset, onboarding, profile,
   dashboard, roadmap, assessment, learning resources, jobs, and supported
   resume upload/analysis including an approved fixture near the existing size
   limit. Confirm multiple cookies are still set where expected, unauthorized
   requests remain blocked, and changes with missing CSRF tokens are rejected.
   Review consumers of direct Render routes before enabling enforcement. Direct
   Django admin, static assets and API calls will require the shared secret.
   The only public exception is GET and HEAD on the exact liveness path.
6. Set `BACKEND_ORIGIN_PROTECTION_ENABLED=true` on Render and restart or
   redeploy to load it. Repeat the health and API probes and a browser smoke
   test. A missing or malformed enabled secret stops Django startup.

### PowerShell verification

```powershell
$frontend = 'https://maverick-ai-career-skill-gap-roadma.vercel.app'
$backend = 'https://maverick-career-api.onrender.com'
curl.exe -sS -I "$frontend/api/v1/health/"
curl.exe -sS -I -H "X-Backend-Origin-Secret: incorrect" "$frontend/api/v1/health/"
curl.exe -sS -I "$backend/api/v1/health/"
curl.exe -sS -o NUL -w "%{http_code}\n" "$frontend/api/v1/auth/me/"
curl.exe -sS -o NUL -w "%{http_code}\n" "$backend/api/v1/auth/me/"
```

Expect three HTTP 200 health responses and the verification marker on both
Vercel responses only. After enforcement, expect HTTP 401 for the unauthenticated
Vercel API request and HTTP 403 for direct Render. Check platform logs for
status and timing only. Keep request headers, cookies and secrets out of logs.

For rollback, restore the last known working Vercel deployment carrying the
current key, or set the Render flag to false before reverting to a rewrite
without the credential. Disabling the flag reopens direct access. For planned
rotation, generate a fresh key, coordinate a maintenance window, update both
platforms and deploy both while enforcement remains enabled. A key mismatch
will return HTTP 403 during the transition. Repeat the probes and retire old
deployments holding the previous key.

This is application-layer protection. Render's public listener still receives
traffic. Requests admitted by Vercel, including through aliases with weaker
rules, receive the same credential. The rewrite uses the existing Hobby routing
path and introduces no Function or additional hosting service. The documented
external proxy timeout is 120 seconds. Check usage and firewall coverage in the
Vercel project. [Vercel routing limits](https://vercel.com/docs/limits)

## Hosted authentication routing

Set Vercel's build-time `VITE_API_BASE_URL=/api/v1`. The browser sends requests
to its current Vercel origin, and `frontend/vercel.json` forwards them to Render
with their original API path and trailing slash. Vercel serves existing static
files before using the React fallback for application routes. The separate
`/ats-api/` route strips cookies, authorization, and CSRF headers before sending
requests to the ATS provider, and discards that provider's cookie responses.

On Render, set `DJANGO_ALLOWED_HOSTS` to the actual upstream host Django receives
and include only any additional host that routing verification shows is needed.
Set `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and
`FRONTEND_BASE_URL` to the canonical HTTPS frontend origin as shown above.
Leave `CSRF_COOKIE_DOMAIN` and `AUTH_COOKIE_DOMAIN` unset for host-only cookies.
Keep the deployed Secure and HttpOnly settings. The app defaults to
`CSRF_COOKIE_SAMESITE=None` and `AUTH_COOKIE_SAMESITE=None`. Preserve those values
until the hosted topology has been verified across supported browsers. Keep
`DJANGO_SECURE_SSL_REDIRECT=false` and `DJANGO_TRUST_X_FORWARDED_PROTO=false` for
the documented edge TLS mode. Change proxy trust only after verifying that the
trusted proxy overwrites the protocol header.

In a preview, check sign-in, refresh, sign-out, password recovery with a test
account, direct navigation to a protected route, and that the ATS upstream sees
no Maverick credentials. Verify with third-party cookies blocked. For a 403,
record only the request path, status, timestamp, and `X-Request-ID` when present.
Render logs use that ID to distinguish CSRF origin, cookie, and token failures
from permission rejections. Keep request bodies, cookies, token headers, and
reset links out of diagnostics.

Follow the [Gmail OAuth setup](AUTHENTICATION.md#gmail-api-setup), then enter the mail
variables on the Render service's **Environment** page. Coordinate the environment
change with deploying the revision containing `common.gmail.EmailBackend`.
**Save only** can stage the variables for that next deployment. Verify the deployed
health endpoint and use a controlled account to request and complete a password
reset. Confirm receipt and that the reset link uses the approved frontend origin.
After verification, remove the old SMTP-only variables and revoke the unused Gmail
App Password. [Render environment configuration](https://render.com/docs/configure-environment-variables)

## Verification before merge

From `backend` with the virtual environment activated:

```powershell
python manage.py check --deploy
python manage.py collectstatic --noinput --dry-run
python manage.py test api.tests common.test_gmail apps.accounts.tests apps.accounts.test_password_recovery
```

Tests use Django's isolated test database. They do not modify the shared
development database. Mail tests use Django's locmem backend or mocked Gmail
responses. No test sends real email.

## Controlled production migrations

Do not apply migrations from a developer machine. For a model change:

1. Create and review migrations on the feature branch.
2. Run the migration checks and isolated test suite.
3. Review the SQL for destructive or long-running operations.
4. Obtain backend-team approval and merge the migration into `main`.
5. Back up or verify Neon recovery coverage.
6. Run the approved migration against the production database during the
   coordinated release window:

   ```bash
   cd backend
   python manage.py migrate --noinput
   ```

7. Verify migration status and the health endpoint after migration.

The Render build does not apply migrations automatically. This keeps schema
changes controlled and prevents an unreviewed deployment from changing the
production database.

## Adding future APIs

New APIs should be added under the existing Django/DRF project and versioned
URL structure. Keep existing `/api/v1/` contracts compatible, add tests, and
merge approved changes into `main`. Render automatically rebuilds and starts
the same WSGI service; no new deployment architecture is required.
## Authentication rate-limit diagnostics

For HTTP 429, capture `X-Request-ID`, `Retry-After`, the path, and the time.
Render's `maverick.auth` log correlates the ID with the rejected scope, wait
time, peer category, and whether a forwarding header was present. The logs
omit addresses and header values. The public recovery response stays generic.

Recovery limits remain 10/hour per connection peer, 3/hour per normalized
email, and 10/hour per connection peer for reset submission. A loopback peer
can represent many visitors. Do not switch to a forwarded address until
authorized staging checks verify header overwrite and append behavior, direct
origin access, and spoof resistance on every ingress path. LocMemCache counts
are per worker and reset when that worker restarts. A shared cache or a change
to the rate policy requires separate review.

Registration, login, and refresh still use DRF's default scoped client
identification. Review their forwarding-header trust along with recovery
before choosing a shared client resolver. Production HTTPS scheme trust does
not establish the client IP.

For failed registration or refresh, capture the request path, status or
browser network error, duration, redirect chain, and `Rndr-Id` if available.
Correlate the time with Render access logs, worker timeouts, application
exceptions, and the active deployment SHA. A missing browser response does
not establish whether registration was committed. Check sign-in before
repeating an uncertain registration attempt.

After approval, release the backend and frontend revisions together. Verify
health, signup, login, refresh, recovery delivery, and 429 cooldown on the
target hosting path with a designated test account. If the release regresses,
roll back both services to their last known good deployments. This patch
requires no migration or production environment change.

## Verify production recovery email

Before releasing this revision, verify that the Render service already has
`EMAIL_BACKEND=common.gmail.EmailBackend`, all three `GMAIL_*` credentials,
a valid `EMAIL_HOST_USER`, a matching `DEFAULT_FROM_EMAIL`, and one HTTPS
`FRONTEND_BASE_URL`. Production startup now rejects a missing or alternate
backend and invalid local Gmail configuration. The startup check validates
settings without contacting Google.

From the candidate release's `backend/` directory with Render's production
environment available, run:

```bash
python manage.py shell --settings=config.settings.production -c "from django.conf import settings; print('Configured backend:', settings.EMAIL_BACKEND); print('Gmail settings validated locally; provider connection not tested.')"
```

This reads configuration and prints the backend class only. It sends no email,
queries no application data, and prints no credentials or sender address.

After an authorized release, submit one recovery request for a designated
eligible test account and record the POST's `X-Request-ID`. Search Render logs
for that ID under `maverick.recovery`.

| Event | Interpretation |
| --- | --- |
| `backend_gmail` | The request selected the validated Gmail backend |
| `account_eligible`, `delivery_started`, `sender_validated` | Recovery reached the mail backend with a valid sender configuration |
| `delivery_skipped` | Eligibility or the reset-link origin prevented delivery. See the preceding event |
| `oauth_accepted provider_status=200` | Google returned a usable OAuth credential |
| `gmail_send_started` | Django attempted to call the Gmail send endpoint |
| `gmail_send_response provider_status=200`, then `delivery_accepted` | Gmail accepted the message. Verify receipt separately |
| `oauth_*failed`, `oauth_invalid_*`, `oauth_rejected`, or `delivery_failed` | Inspect the preceding fixed event and any provider status to locate the failure |

A CSRF rejection or HTTP 429 occurs before this trace. A generic recovery
HTTP 200 does not distinguish delivery from a skip or handled failure.
Correlation IDs are safe to share with the team. Keep recovery links, email
addresses, and credentials out of diagnostic reports.
