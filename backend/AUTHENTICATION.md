# Backend authentication

The API uses Django's built-in `User` model and SimpleJWT. Registration creates a user after email verification. The normalized email is used as the username within Django's 150-character limit. Longer emails use a deterministic username derived from the address. Django's unique username index guards concurrent account creation. Registration also checks legacy users by email before creating an account. The accounts migration adds two registration-specific tables and leaves existing users and their credentials intact.

## Password requirements

New passwords for student registration and reset must contain 8 to 128 characters, including an uppercase letter, a lowercase letter, a decimal digit, and a punctuation mark or symbol. Unicode code points count as individual characters. Spaces count toward length but do not satisfy the special-character rule.

Django checks common passwords, entirely numeric passwords, and similarity to account attributes. Login verifies the stored password hash without applying the new-password rules, so existing accounts keep their passwords. Django's built-in password change forms also use the configured validators.

## Token and browser lifecycle

- Access JWTs are HS256-signed, contain the user ID and standard token claims, and expire after 10 minutes. Send them as `Authorization: Bearer <access>` and keep them in application memory.
- Refresh JWTs expire after 7 days. Login places them only in the `maverick_refresh` HttpOnly cookie scoped to `/api/v1/auth/`. Refresh reads only that cookie, rotates it, and blacklists the prior token. Never send a refresh token in JSON or expose it to JavaScript.
- Logout blacklists the presented refresh token and clears the cookie. A previously issued access token remains valid until its 10-minute expiry; access-token revocation is not implemented.
- SimpleJWT blacklist checks reject replay of a rotated token. Each successful refresh issues a new seven-day JWT and resets the cookie's seven-day Max-Age. Rotation provides a sliding session.
- On startup the frontend bootstraps CSRF, exchanges the HttpOnly cookie and verifies the user with `GET /api/v1/auth/me/`. Protected routes wait for that result and keep their current URLs. A restored session at `/` goes to `/dashboard`.
- The frontend shares one refresh request per tab and uses Web Locks to serialize cookie-changing requests across same-origin tabs where supported. BroadcastChannel carries a credential-free session-change notification, which causes other tabs to clear cached auth data and revalidate against the server.
- If logout receives HTTP 401, the frontend tries a single cookie exchange and retries logout with the current access token. If the server cannot be reached, the tab clears its authentication state and reports that logout could not be confirmed.

## CSRF, CORS, and cookies

Call `GET /api/v1/auth/csrf/` with credentials included before login, refresh, and logout. The response contains `csrfToken`; send it in `X-CSRFToken` for those POST requests. Django CSRF middleware remains enabled and those views explicitly enforce CSRF checks. The CSRF cookie is HttpOnly in production; JavaScript uses the bootstrap response token.

CORS allows only configured `DJANGO_CORS_ALLOWED_ORIGINS` and permits credentials. Never configure wildcard origins with credentials. Production defaults both the refresh cookie and CSRF cookie to `SameSite=None; Secure` for a cross-site Vercel/Render deployment. Browser third-party-cookie rules can still block this arrangement; a frontend and API on subdomains of the same registrable custom domain are preferred. Set cookie domains only when the deployment actually requires a shared domain. For local HTTP development, refresh cookies default to `Secure=False; SameSite=Lax`.

## Endpoints

All paths are under `/api/v1/auth/`.

| Method and path | JSON body | Required credentials and headers | Success and cookies | Common errors |
| --- | --- | --- | --- | --- |
| `GET csrf/` | — | Public | 200 `{csrfToken}`, sets `csrftoken` | 405 for unsupported methods |
| `POST register/` | `full_name`, `email`, `password`, `confirm_password` | JSON, CSRF header and cookie | 202 `{success, message, challenge_id, resend_after}` | 400 validation, 403 CSRF, 429 rate limit, 503 mail submission failure |
| `POST register/resend/` | `challenge_id` | JSON, CSRF header and cookie | 202 same shape as register, with a replacement OTP sent by email | 400 validation, 403 CSRF, 409 unavailable challenge, 429 cooldown or rate limit, 503 mail submission failure |
| `POST register/verify/` | `challenge_id`, six-digit `code` string | JSON, CSRF header and cookie | 200 `{success, message, access, user}`, sets `maverick_refresh` | 400 invalid, expired or exhausted OTP, 403 CSRF, 409 unavailable challenge or registration, 429 rate limit |
| `POST login/` | `email`, `password` | `Content-Type: application/json`, `X-CSRFToken`, `csrftoken` cookie | 200 `{success, message, access, user}`, sets `maverick_refresh` | 400 invalid fields, 401 invalid credentials, 403 CSRF, 429 rate limit |
| `POST token/refresh/` | — | `X-CSRFToken`, `csrftoken` and `maverick_refresh` cookies | 200 `{success, message, access}`, rotates `maverick_refresh` | 401 missing or invalid refresh cookie, 403 CSRF, 429 rate limit. Invalid refresh cookies are cleared. |
| `POST logout/` | — | `Authorization: Bearer <access>`, `X-CSRFToken`, `csrftoken` cookie. Send `maverick_refresh` if present. | 200 `{success, message}`, clears `maverick_refresh` and blacklists a valid refresh token belonging to the authenticated user | 401 missing or invalid access token, 403 CSRF, 429 rate limit |
| `GET me/` | — | `Authorization: Bearer <access>` | 200 `{success, user}` | 401 missing or invalid access token, 429 rate limit |

`user` contains `id`, `full_name`, `email`, and `is_active`. For example, invalid login credentials return `{"success":false,"message":"Invalid email or password."}`. Validation errors include an `errors` object keyed by field. CSRF rejections return 403 with `{"success":false,"message":"CSRF verification failed."}`. Authentication responses handled by the API views specify `Cache-Control: no-store`.

Example login request:

```http
POST /api/v1/auth/login/
Content-Type: application/json
X-CSRFToken: <bootstrap-token>

{"email":"student@example.com","password":"<password>"}
```

Example login response (the refresh value is only in the Set-Cookie header):

```json
{"success":true,"message":"Login successful.","access":"<short-lived-access-token>","user":{"id":1,"full_name":"Student Name","email":"student@example.com","is_active":true}}
```

## Configuration and local setup

Set `JWT_SIGNING_KEY` to a dedicated random key of at least 64 characters. Keep it separate from `DJANGO_SECRET_KEY`, server-side only, and different across development and production. Generate with `python -c 'import secrets; print(secrets.token_urlsafe(64))'`; put the value in the ignored backend `.env` for local work and in Render environment settings for production. Do not place it in React/Vite variables.

Other auth settings are `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_DOMAIN`, `CSRF_COOKIE_SAMESITE`, and `CSRF_COOKIE_DOMAIN`. Production forces secure cookies; defaults use `SameSite=None` and no cookie domain. Keep CORS and CSRF origins explicit. No issuer or audience is configured because this API is the sole token issuer and verifier; adding either requires coordinated deployment values.

Install dependencies and apply the app migrations, including SimpleJWT's blacklist tables:

```bash
cd backend
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Render production setup

| Environment variable | Production value or example |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
| `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY` | Two separate random secrets. Use 64 or more characters for each. |
| `DJANGO_ALLOWED_HOSTS` | API hostnames, for example `api.example.com` |
| `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Explicit HTTPS frontend origins, for example `https://app.example.com` |
| `DATABASE_URL` | Neon PostgreSQL connection URL with TLS, for example `postgresql://USER:PASSWORD@DB/NAME?sslmode=verify-full` with the client configured for its trusted CA roots. |
| `AUTH_COOKIE_SAMESITE`, `CSRF_COOKIE_SAMESITE` | Default `None` for cross-site deployments. Use `Lax` where frontend and API use HTTPS subdomains of the same site. |
| `AUTH_COOKIE_DOMAIN`, `CSRF_COOKIE_DOMAIN` | Leave empty for API-host-only cookies. Production forces `Secure` for the refresh, CSRF, and Django session cookies. |
| `DJANGO_TRUST_X_FORWARDED_PROTO`, `DJANGO_SECURE_SSL_REDIRECT` | Default `False` for both on Render. |
| `DJANGO_HSTS_SECONDS` | Default `0`. Configure Django HSTS only after HTTPS and Django's secure-request detection are verified. |

[Render's public edge](https://render.com/docs/web-services) redirects public HTTP requests and terminates HTTPS, then forwards HTTP to Django. Use the public HTTPS URL for all auth requests, and keep the backend listener behind the trusted edge. Exclude direct/private HTTP access to the API from the deployment arrangement.

Enable `DJANGO_TRUST_X_FORWARDED_PROTO` only after confirming at the actual ingress that the trusted proxy strips incoming values, including duplicates and comma-separated values, writes the real scheme, and cannot be bypassed. Keep Django redirects off when the edge already handles them. For deployments using app-side redirects, verify Django detects an HTTPS request before enabling them. If using Django HSTS, start with a short max-age and verify the header over public HTTPS before increasing it. Subdomain coverage and preloading are disabled. If the edge supplies HSTS, verify its public response header. See [Django's proxy settings](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header).

Run `python manage.py migrate` as a deployment step. From a staging deployment, check that public HTTP redirects and HTTPS returns a response without a loop. Verify the HTTPS cookie attributes, trusted-origin login and refresh, untrusted-origin rejection, logout, and cookie behavior in supported browsers. Application throttles use the Django cache and are baseline protection against abuse. Apply deployment-level rate limits where available.

## React, Axios, and Postman

Use an HTTPS API base URL. HTTPS encrypts the request and response in transit between the client and the edge. TLS decrypts the response before Axios and Postman display the JSON.

1. Call `GET /api/v1/auth/csrf/` with Axios `withCredentials: true` and read `response.data.csrfToken`.
2. Post email and password to `/api/v1/auth/login/` with `withCredentials: true` and `X-CSRFToken: <csrfToken>`.
3. Keep the returned access token in memory and send it as `Authorization: Bearer <access>` to `me/` and `logout/`.
4. Enable `withCredentials: true` and send `X-CSRFToken` on refresh and logout. Coordinate refreshes so only one request rotates the cookie at a time. If Vercel and Render domains are treated as third-party by the browser, use same-site HTTPS custom domains such as `app.example.com` and `api.example.com`, or verify an approved deployment arrangement that supplies equivalent cookie behavior.

In Postman, use the same HTTPS API hostname for every request and leave certificate verification enabled. Keep the cookie jar enabled and inspect cookies and response headers locally. Copy the JSON `csrfToken` into the `X-CSRFToken` header for the applicable POST requests.

## Registration email verification

Registration uses the same Django transactional email helper and Gmail REST backend as password recovery. A `202` indicates that the configured mail backend accepted the message. Inbox arrival depends on the recipient's mail service. A backend failure returns a sanitized `503`. The pending response is the same for existing and new addresses. Existing accounts stay usable and registration cannot overwrite their credentials.

PostgreSQL stores a short-lived challenge with the normalized address, a Django password hash and an HMAC of the code bound to the registration challenge and address. The code is six digits, expires after five minutes by default and can be used once. Resending invalidates the current code. Verification consumes the pending row and creates the account in one transaction. The frontend holds the challenge ID and input in memory, signs in through the existing JWT session flow and opens mandatory onboarding.

The default cooldown is 60 seconds, with five incorrect submissions allowed per issued code. In a rolling 15 minutes, an address can receive one initial send plus three replacements and make up to 15 verification submissions. Recreating a challenge shares the same email limits. The corresponding peer and global limits are 30 and 120 sends, and 75 and 300 verification submissions. Failed mail submissions count toward send limits. The `REGISTRATION_OTP_*` overrides are in [`.env.example`](.env.example). Peer limits use Django's immediate network peer, so a shared proxy can share a quota. Keep the Django signing secret stable across instances to preserve challenge verification and rate-limit keys.

Abandoned challenges become unusable 15 minutes after the latest issuance. Registration traffic removes expired challenges and counters in bounded batches. A successful verification removes the challenge immediately. Rate-limited responses include `Retry-After`.

For a release, apply the additive `accounts.0001_initial` migration on the approved target database before serving the new backend. Release the backend and frontend together because signup now expects a challenge response. Use a fresh, controlled address for an approved email smoke test. Check signup, incorrect and expired codes, resend, automatic sign-in, onboarding, and existing-user sign-in and recovery.

The Django tests use an in-memory email backend and disposable PostgreSQL. For the browser regression, build the frontend with `VITE_API_BASE_URL=/api/v1`, set `CHROME_PATH` to a local Chromium executable, and run `node --test registration.browser.mjs` from `frontend/`. The test serves the production files locally and uses synthetic API responses. Set `OTP_FRONTEND_BUILD` if the build is outside `frontend/dist/`.

## Password recovery

Use the existing CSRF bootstrap and send the CSRF cookie and `X-CSRFToken` with both JSON requests.

| Endpoint under `/api/v1/auth/` | Body | Result |
| --- | --- | --- |
| `POST forgot-password/` | `email` | 200 generic acknowledgement for valid, throttled-in requests regardless of eligibility or delivery outcome |
| `POST reset-password/` | `uid`, `token`, `password`, `confirm_password` | 200 with `success` and `message`, and clears the refresh cookie. Invalid links and password validation errors return 400. |

Both endpoints return 403 for rejected CSRF and 429 when throttled. The link points to `/reset-password?uid=…&token=…` on `FRONTEND_BASE_URL`. The frontend route should read those parameters, submit them with the new password and confirmation, then redirect to login on success. Set the reset page's referrer policy to `no-referrer` and exclude its query string from analytics and request logs.

Django checks the account-bound token's age and the password validators. A successful reset changes the password hash and blacklists the user's outstanding refresh tokens in one PostgreSQL transaction. Account row locks serialize login, refresh, and concurrent reset submissions. Issued access tokens expire on their normal schedule within 10 minutes. Accounts with ambiguous legacy email addresses, inactive accounts, and accounts with unusable passwords receive no recovery email.

### Gmail API setup

Render Free blocks outbound SMTP ports 25, 465, and 587. The Gmail backend sends MIME messages over HTTPS using OAuth for the application's dedicated sender. Students use the existing Maverick login. [Render SMTP rules](https://render.com/articles/can-i-send-email-over-smtp-from-render) · [Gmail sending guide](https://developers.google.com/workspace/gmail/api/guides/sending)

1. Create or select a Google Cloud project owned by the team. Enable the Gmail API. Configure the OAuth consent screen with the app name and contact information. Choose Internal only if the sender and project are eligible under the same Google Workspace organization. For External Testing, add the designated sender as a test user.
2. Add only the `https://www.googleapis.com/auth/gmail.send` scope. Create a **Web application** OAuth client and register `https://developers.google.com/oauthplayground` as an authorized redirect URI. [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
3. In Google's OAuth 2.0 Playground, open the settings gear, select **Use your own OAuth credentials**, and enter that client ID and secret. Request offline access and authorize only `gmail.send` while signed into the designated sender mailbox. Exchange the authorization code for tokens and save the **refresh token** directly to the backend environment. Keep the ID, secret, and refresh token out of source, screenshots, chat, and Vercel. [OAuth Playground](https://developers.google.com/oauthplayground/) · [Google OAuth documentation](https://developers.google.com/identity/protocols/oauth2)
4. For External Testing, Gmail-scope refresh tokens expire after seven days. Before a sustained deployment, publish the consent configuration as appropriate and check Google's sensitive-scope verification requirements for your audience. Authorize the sender again after changing publishing status or when access is revoked. A revoked grant, sender password change, or Workspace policy can also invalidate a token. [Refresh-token expiration](https://developers.google.com/identity/protocols/oauth2#expiration)

| Variable | Value |
| --- | --- |
| `EMAIL_BACKEND` | `common.gmail.EmailBackend` to send through Gmail |
| `GMAIL_CLIENT_ID` | OAuth client ID |
| `GMAIL_CLIENT_SECRET` | OAuth client secret |
| `GMAIL_REFRESH_TOKEN` | Offline refresh token for the designated sender |
| `EMAIL_HOST_USER` | The authorized mailbox address |
| `DEFAULT_FROM_EMAIL` | `Maverick Accounts <your-gmail-address@gmail.com>`, using the same mailbox. Defaults to that format when omitted. |
| `EMAIL_TIMEOUT` | Per HTTPS operation, 1–30 seconds. Defaults to 10. |
| `FRONTEND_BASE_URL` | The deployed frontend's HTTPS origin on Render |

Remove `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, and `EMAIL_HOST_PASSWORD` after verifying the Gmail rollout. These settings are unused by the Gmail backend. For local development, leave the dummy backend selected to discard email, or use Django's in-memory backend in tests. To verify real delivery locally, set the Gmail variables in the ignored backend `.env` with a designated test mailbox.

### Manual Gmail API and Postman testing

From `backend/`, with the Gmail backend explicitly selected, run the smoke test with a mailbox you control. It prints `True` when Gmail accepts the message. Check the inbox to verify delivery.

```bash
python manage.py shell --settings=config.settings.development -c "from common.email import send_transactional_email; print(send_transactional_email(recipient='your-test-mailbox@example.com', subject='Maverick Gmail API smoke test', text='Gmail API smoke test', html='<p>Gmail API smoke test</p>'))"
```

1. In Postman, call `GET /api/v1/auth/csrf/`, keep the cookie jar enabled, and send the returned `csrfToken` as `X-CSRFToken` on subsequent POSTs to the same origin.
2. Send `{"email":"student@example.com"}` to `POST /api/v1/auth/forgot-password/`, using an active Maverick account whose inbox you can access. Expect HTTP 200 and the generic acknowledgement.
3. Copy `uid` and `token` from the email link and submit them to `POST /api/v1/auth/reset-password/` with `password` and `confirm_password`. Expect HTTP 200. Reusing the link returns HTTP 400. Verify login with the new password.

Forgot requests allow 10 per hour per connection IP and 3 per hour per normalized email. Reset submissions allow 10 per hour per connection IP. The Django cache limits are process-local and best effort under concurrency. Behind a reverse proxy, the backend may see a shared proxy address. Enforce client-IP limits at the trusted ingress for a multi-worker or proxied deployment.

Delivery runs synchronously. It may require an OAuth refresh and a send request. Gmail can throttle or reject sends, and acceptance does not guarantee inbox delivery. A timeout can leave delivery uncertain, so the backend does not replay the send. Eligible requests can take longer even though eligible and ineligible requests receive identical response bodies and statuses within the rate limits. [Gmail error handling](https://developers.google.com/workspace/gmail/api/guides/handle-errors)

## Security review snapshot

| Area | Status | Evidence or limit |
| --- | --- | --- |
| Password hashing and safe response fields | PASS | Registration uses `create_user`; tests assert hash verification and omission of credentials. |
| Generic login failures and inactive users | PASS | Authentication tests compare unknown-user and wrong-password responses and cover inactive accounts. |
| Email enumeration through duplicate registration | LOW | Duplicate signup returns an email-specific validation error to satisfy the registration contract; the endpoint is throttled. `test_registration_normalizes_email_and_enforces_case_insensitive_uniqueness` documents current behavior; use uniform signup responses if enumeration needs mitigation. |
| Access lifetime and token type | PASS | Ten-minute access lifetime and tests reject expired access and refresh tokens on protected routes. |
| Refresh rotation, blacklist, and replay | PASS | Refresh view delegates rotation to SimpleJWT; tests assert old JTI is blacklisted and replay returns 401. |
| CSRF on cookie-writing auth endpoints | PASS | Login, refresh, and logout are decorated with `csrf_protect`; tests require CSRF. |
| Credentialed CORS | PASS | Explicit origin allowlist remains required; CORS credentials enabled without wildcard origin support. |
| Browser support for cross-site cookies | NOT TESTED | Must be verified in supported browsers against actual Vercel and Render/custom-domain origins. |
| Distributed credential-stuffing defense | NOT TESTED | Configure and verify Render/edge rate limits in addition to DRF throttles. |
| Immediate access-token revocation | NOT APPLICABLE | Access tokens remain valid until expiry; only refresh-token issuance is revoked at logout. |
| Token-family reuse detection | NOT APPLICABLE | SimpleJWT blacklist handles a replayed old token but no family compromise detection is claimed. |

This is a focused authentication implementation review, not a security certification of the wider application.
