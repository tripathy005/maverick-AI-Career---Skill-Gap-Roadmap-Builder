# Mavericks frontend

The frontend uses React, JSX, Vite and ESLint. Run these commands from this directory.

```powershell
npm.cmd ci
npm.cmd run dev
```

Use `npm.cmd run lint`, `npm.cmd run build` and `npm.cmd run format:check` to verify changes. Copy `.env.example` to `.env.local` if you need to override the public API base URL. The setup screen makes no API requests.
# API configuration

After successful registration, the frontend calls the existing login flow with
the submitted email and password, then opens `/dashboard`. If login fails after
account creation, the user is sent to `/login` with a confirmation message; the
registration request is not repeated. Password fields are cleared after the
attempt, and the access token remains in memory through the existing auth client.

## Resume Analyzer

The existing `/resume` route uses a separate browser Axios client for ATS CV Maker.
Set `VITE_ATS_API_BASE_URL=/ats-api` in local and Vercel environments. Vite
proxies the three approved endpoints during development; Vercel routes them to
the fixed HTTPS provider origin with request credential and response cookie
headers removed. The existing `VITE_API_BASE_URL` remains the Django API.
Resume files and results stay in React memory and are not stored by Maverick.
The user must select a PDF or DOCX of at most 5,000,000 bytes and consent to
external processing before analysis.

Real uploads remain disabled until the team obtains provider permission for
proxy integration, reviews its data retention terms, and verifies both local
and deployed proxy credential isolation with synthetic resumes. Then set
`VITE_ATS_UPLOADS_ENABLED=true` in the desired Vite environment and rebuild.
This flag only disables the application upload UI; the proxy routes themselves
are public and must not be treated as authorization or an upload access control.
The development health URL is `http://localhost:5173/ats-api/health`; after
deployment, check `/ats-api/health` on the Vercel domain before testing uploads.
Existing private `.env` files containing the previous absolute ATS URL must be
updated manually. Keep `VITE_API_BASE_URL=/api/v1` in Vercel and the existing
local Django API setting unchanged.
The API provider's repository describes in-memory parsing but this has not been
independently verified for its hosted instance. Never put secrets in `VITE_*`.

For local development, copy `.env.example` to `.env.development.local` and set
`VITE_API_BASE_URL=http://localhost:8000/api/v1`. The local default is the same
URL. The `.local` file is ignored by Git.

In Vercel, set the Production environment variable
`VITE_API_BASE_URL=/api/v1`, then rebuild
and redeploy the frontend. Vercel forwards `/api/v1/*` to the existing Render
backend before the SPA fallback. Production builds require this variable;
absolute production URLs must use HTTPS. All authentication requests use the shared
client in `src/api/apiClient.js`; it sends credentials for the refresh cookie
and obtains CSRF tokens from `/auth/csrf/` responses.

If deployed requests still target localhost, check the Vercel variable and
redeploy because Vite embeds its value at build time. For CORS or CSRF errors,
confirm Render allows the exact Vercel origin in both Django origin lists.
Cross-site browser cookie restrictions may require approved same-site custom
domains for the frontend and API.

### Session restoration

Startup restores the session through CSRF bootstrap, a single refresh exchange,
and current-user verification before checking onboarding. Temporary network
errors and HTTP 5xx responses can trigger two additional attempts on the CSRF
and current-user reads, with delays of 750 ms and 1,750 ms. Each read has a
20-second timeout. The refresh POST has its own 20-second timeout and is never
automatically replayed, because Django may already have rotated the cookie.

Use Try Again on the recovery screen after a temporary failure. If Django
already issued an access token, the app first retries current-user verification.
For a hosted incident, capture the failing request path, status or network
error, duration, and any support reference shown. Match the timestamp or
request ID in Vercel and Render logs. Keep cookies, request bodies, and
authorization headers out of shared diagnostics.
For the proxy, leave `AUTH_COOKIE_DOMAIN` and `CSRF_COOKIE_DOMAIN` unset on
Render so cookies remain host-only for the browser's Vercel origin. Keep
`DJANGO_CSRF_TRUSTED_ORIGINS` set to the exact Vercel HTTPS origin and retain
secure cookies. After deployment, verify the CSRF and refresh `Set-Cookie`
headers, request cookies, login, refresh, logout, and cache behavior in a real
browser. Vercel external rewrites are uncached by default; do not enable
rewrite caching for `/api/v1/*`.
