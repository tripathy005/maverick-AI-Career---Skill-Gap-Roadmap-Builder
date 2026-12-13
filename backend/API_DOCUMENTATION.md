# Maverick API Documentation

The backend uses `drf-spectacular` to generate an OpenAPI 3 schema and interactive documentation.

## Local URLs

With the development server running:

- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- Raw OpenAPI schema: `http://127.0.0.1:8000/api/schema/`

Documentation routes are available with non-production settings. They are deliberately not registered when `DJANGO_SETTINGS_MODULE=config.settings.production`.

## JWT authorization

1. Call `POST /api/v1/auth/login/` and copy the `access` value from the response.
2. Click **Authorize** in Swagger UI.
3. Enter `Bearer <access-token>` (or just the token if Swagger supplies the scheme).
4. Click **Authorize**, then use **Try it out** on protected endpoints.

Access tokens expire according to the existing Simple JWT settings. No credentials or tokens are stored in the documentation configuration.

## API groups

The documented API is organized as Authentication and Authorization, Student Onboarding, Learning Resources, Jobs, Assessments, Career Roadmap, and Administration and System APIs. Roadmap endpoints are described in [ROADMAPS.md](ROADMAPS.md). Only implemented routes are exposed; documentation does not create placeholder endpoints.

## Documenting new endpoints

Prefer existing serializers for request and response schemas. Add `extend_schema` or `extend_schema_view` to a view when automatic introspection cannot describe a request, response, parameter, status code, or example accurately. Keep summaries and descriptions aligned with actual behavior.

## Schema export and validation

From `backend/` with the virtual environment active:

```powershell
python manage.py spectacular --file schema.yaml --validate --settings=config.settings.development
```

The generated `schema.yaml` is an export artifact and should not contain secrets or real student data.

## Troubleshooting

- Confirm `drf-spectacular` is installed with `python -m pip check`.
- Ensure the server is using `config.settings.development`.
- If Django cannot load PostgreSQL, resolve the local psycopg DLL/Application Control issue before validating the schema.
- A production deployment intentionally returns 404 for these documentation routes unless an explicit protected production documentation policy is implemented.
