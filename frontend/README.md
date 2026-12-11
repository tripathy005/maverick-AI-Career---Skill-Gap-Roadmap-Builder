# Mavericks frontend

The frontend uses React, JSX, Vite and ESLint. Run these commands from this directory.

```powershell
npm.cmd ci
npm.cmd run dev
```

Use `npm.cmd run lint`, `npm.cmd run build` and `npm.cmd run format:check` to verify changes. Copy `.env.example` to `.env.local` if you need to override the public API base URL. The setup screen makes no API requests.
# API configuration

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

For the proxy, leave `AUTH_COOKIE_DOMAIN` and `CSRF_COOKIE_DOMAIN` unset on
Render so cookies remain host-only for the browser's Vercel origin. Keep
`DJANGO_CSRF_TRUSTED_ORIGINS` set to the exact Vercel HTTPS origin and retain
secure cookies. After deployment, verify the CSRF and refresh `Set-Cookie`
headers, request cookies, login, refresh, logout, and cache behavior in a real
browser. Vercel external rewrites are uncached by default; do not enable
rewrite caching for `/api/v1/*`.
