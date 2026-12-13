# User onboarding and career profile

The `apps.onboarding` app uses the existing JWT authentication, DRF exception handler, and PostgreSQL connection. The authenticated account supplies the owner's identity and the response's `full_name` and `email`.

## Apply the migration

From `backend/`, with the development settings pointed at your intended development database:

```bash
python manage.py migrate onboarding --settings=config.settings.development
```

Migration `0001_initial` creates a profile with a unique, cascading one-to-one user relationship. Programming languages and technical skills use child rows with a case-folded name unique within each profile and category. Projects use child rows. Tools, certification names, and each project's technology names are stored as PostgreSQL arrays. The profile stores its completion flag and creation and modification timestamps.

## Postman and frontend contract

Use an API origin such as `http://localhost:8000` locally. Log in through the existing auth API and copy the returned access token. Send these headers on all onboarding requests. The existing auth routes retain their own CSRF requirements.

```http
Authorization: Bearer <access-token>
Accept: application/json
Content-Type: application/json
```

| Method and path | Body | Success |
| --- | --- | --- |
| `GET /api/v1/onboarding/options/` | None | 200 with `success` and `options` |
| `GET /api/v1/onboarding/profile/` | None | 200 with `success`, `completed`, and `profile` |
| `POST /api/v1/onboarding/profile/` | Full profile | 201 with `success`, `completed`, and `profile` |
| `PATCH /api/v1/onboarding/profile/` | Fields to replace | 200 with `success`, `completed`, and `profile` |

Load `options` for the dropdown labels and machine values. Each item in `options.career_domains` contains `value`, `label`, and `roles`, which are also `{value, label}` objects. Populate the role dropdown from the selected domain. Use the strings in `options.suggestions` for autocompletion. The three knowledge collections also accept custom entries.

Before creation, `GET /profile/` returns `{"success":true,"completed":false,"profile":null}`. After a successful create, use the server's `completed` flag to advance the frontend flow. Completion is set only after successful validation and persistence.

### Create a profile

```json
{
  "current_status": "student",
  "qualification": "mca",
  "specialization": "Computer Applications",
  "college": "Example College",
  "work_experience": "none",
  "career_domain": "software_development",
  "target_job_role": "backend_developer",
  "career_objective": "first_job",
  "preparation_duration": "6_months",
  "programming_languages": [{"name": "Python", "proficiency": "intermediate"}],
  "technical_skills": [{"name": "REST APIs", "proficiency": "beginner"}],
  "tools_and_technologies": ["Git", "Postman"],
  "has_previous_projects": true,
  "projects": [
    {
      "title": "Student Records",
      "description": "A web application for managing student records.",
      "technologies_used": ["Python", "Django"]
    }
  ],
  "certifications": ["Introduction to SQL"]
}
```

Send all three knowledge lists explicitly, using `[]` when the user has no entries. College and certifications may be omitted. Send `has_previous_projects` as a JSON Boolean. When true, include at least one project with a title and description. Project technology names are optional. When false, omit projects or send `[]`. Omitted optional lists start empty.

For a successful submission, the response is `{"success":true,"completed":true,"profile":{...}}`. The profile contains the fields above, plus account-derived `full_name` and `email`, server-controlled `completed`, and ISO 8601 `created_at` and `updated_at` timestamps. A duplicate POST returns 400 with an error under `errors.profile`. Use PATCH for subsequent edits.

### Update a profile

PATCH preserves omitted fields and replaces each submitted collection in full. Send a complete object for each submitted project or proficiency entry. Changing career domains may require sending a compatible `target_job_role` in the same request. To remove all previously submitted projects and certifications:

```json
{
  "has_previous_projects": false,
  "projects": [],
  "certifications": []
}
```

Use `[]` to clear any knowledge collection and `""` to clear college. PATCH before creation returns 404. Ownership comes from the authenticated token. User IDs, email, completion flags, and other read-only or unknown fields are rejected in request bodies.

### Validation errors

```json
{
  "success": false,
  "message": "Validation failed.",
  "errors": {
    "target_job_role": ["Choose a role that belongs to the career domain."]
  }
}
```

Missing or invalid access tokens return 401. Invalid field choices, duplicate entries, contradictory project details, and malformed field types return 400. Knowledge lists and certifications accept up to 50 entries each. Projects accept up to 20 entries with up to 30 technology names per project. Knowledge and technology names are limited to 80 characters, certification names and colleges to 200, specialization and project titles to 150, and project descriptions to 2,000. Name lists trim whitespace and reject case-insensitive duplicates.

## Resume and certificate uploads

Files go to the private S3 bucket (server-side encrypted, never public) and are tracked in PostgreSQL (`Resume`, `Certificate`). The S3 key is generated by the server and is never returned. Configure `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_REGION_NAME` and `AWS_S3_USER_DOCUMENTS_PREFIX` in `backend/.env` locally and in Render's environment settings. The IAM user needs only `s3:PutObject`, `s3:GetObject` and `s3:DeleteObject` on that prefix. Without them, uploads return 503. Run `python manage.py migrate onboarding`. Uploads are independent of the onboarding profile, and need only a valid access token.

| Method and path | Body | Result |
| --- | --- | --- |
| `GET /api/v1/onboarding/resume/` | None | `{has_resume, resume}` |
| `POST /api/v1/onboarding/resume/` | multipart `file` (PDF or DOCX) | 201 on first upload, 200 when it replaces the old resume |
| `DELETE /api/v1/onboarding/resume/` | None | Removes the resume. 404 if none. |
| `GET /api/v1/onboarding/resume/download/` | None | `{url, expires_in}`, a 5-minute presigned link |
| `GET /api/v1/onboarding/certificates/` | None | `{count, certificates[]}` |
| `POST /api/v1/onboarding/certificates/` | multipart, repeated `files` field (PDF, PNG, JPEG) | 201 with the created items. Allowed at any time. |
| `DELETE /api/v1/onboarding/certificates/<id>/` | None | Removes one file |
| `GET /api/v1/onboarding/certificates/<id>/download/` | None | Presigned link |

The resume is optional, and uploading a new one replaces the previous record and S3 object. The profile response also carries read-only `has_resume` and `certificate_files_count`. Typed certification names remain in the profile's `certifications` list.

Limits: 5 MB per file, 5 files per request, 25 certificate files per user, and 30 upload requests per hour. The type is decided from the file's contents, not the client-supplied type, and must match the extension. Legacy `.doc` is rejected. Duplicate certificate files (same SHA-256) are rejected. Validation is all-or-nothing per request, with per-file errors under `errors.files`. Other users' ids return 404.

Resume text and certificates are stored only. Extracted skills must stay suggestions until the user confirms them or an assessment verifies them.
