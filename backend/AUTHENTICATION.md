# Backend authentication

The API uses Django's built-in `User` model and SimpleJWT. Registration stores the normalized, case-folded email in both `User.email` and `User.username`; Django's unique username index is the database-level uniqueness guard, including concurrent signup attempts. Existing rows with a different username are also checked against `email__iexact` before signup and supported during login. The built-in model does not enforce uniqueness across `email` itself; adding that constraint safely would require checking production data and an explicit migration plan, so no model migration is introduced here. No custom user model is introduced. New accounts receive no privileged roles.

## Token and browser lifecycle

- Access JWTs are HS256-signed, contain the user ID and standard token claims, and expire after 10 minutes. Send them as `Authorization: Bearer <access>` and keep them in application memory.
- Refresh JWTs expire after 7 days. Login places them only in the `maverick_refresh` HttpOnly cookie scoped to `/api/v1/auth/`. Refresh reads only that cookie, rotates it, and blacklists the prior token. Never send a refresh token in JSON or expose it to JavaScript.
- Logout blacklists the presented refresh token and clears the cookie. A previously issued access token remains valid until its 10-minute expiry; access-token revocation is not implemented.
- SimpleJWT blacklist checks reject a replayed rotated token. This is not token-family compromise detection. Coordinate refresh calls in the frontend with a single-flight mechanism so simultaneous requests do not race to rotate the same cookie.

## CSRF, CORS, and cookies

Call `GET /api/v1/auth/csrf/` with credentials included before login, refresh, and logout. The response contains `csrfToken`; send it in `X-CSRFToken` for those POST requests. Django CSRF middleware remains enabled and those views explicitly enforce CSRF checks. The CSRF cookie is HttpOnly in production; JavaScript uses the bootstrap response token.

CORS allows only configured `DJANGO_CORS_ALLOWED_ORIGINS` and permits credentials. Never configure wildcard origins with credentials. Production defaults both the refresh cookie and CSRF cookie to `SameSite=None; Secure` for a cross-site Vercel/Render deployment. Browser third-party-cookie rules can still block this arrangement; a frontend and API on subdomains of the same registrable custom domain are preferred. Set cookie domains only when the deployment actually requires a shared domain. For local HTTP development, refresh cookies default to `Secure=False; SameSite=Lax`.

## Endpoints

All paths are under `/api/v1/auth/`.

| Method and path | Behavior |
| --- | --- |
| `POST register/` | Creates an account; accepts `full_name`, `email`, `password`, `confirm_password`; responds 201 with safe user fields. |
| `POST login/` | Requires CSRF; accepts email and password; returns access token and safe user fields, and sets the refresh cookie. Invalid credentials use a generic 401. |
| `POST token/refresh/` | Requires CSRF and refresh cookie; returns a new access token and rotates the cookie. |
| `POST logout/` | Requires access JWT, CSRF, and optionally the refresh cookie; blacklists the refresh token and clears the cookie. |
| `GET me/` | Requires access JWT; returns only ID, full name, email, and active status. |
| `GET csrf/` | Public CSRF bootstrap; returns a CSRF token and sets Django's CSRF cookie. |

Example login request:

```http
POST /api/v1/auth/login/
Content-Type: application/json
X-CSRFToken: <bootstrap-token>

{"email":"student@example.com","password":"..."}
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

Production deployment must set `DJANGO_SETTINGS_MODULE=config.settings.production`, strong Django and JWT keys, explicit hosts, CORS origins, CSRF trusted origins, and secure cookie settings. Run migrations as a deployment step. Add edge-level rate limiting for distributed abuse; DRF throttles are application-level baseline protection.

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
