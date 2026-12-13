# Student onboarding and My Profile integration

The existing signup flow signs the student in after registration. The workspace
guard uses the authenticated student's profile response to choose between
onboarding and the requested workspace route. A loading or failed status
request keeps workspace content hidden and offers retry and sign-out. The
public home remains available to signed-out users.

The Django profile view uses a one-to-one profile tied to the authenticated
user. It supports reading a missing or incomplete profile. There is no
draft-save endpoint. The wizard keeps unsaved answers in memory and writes
them on final submission. Reload restores persisted data and clears unsaved
answers. An existing incomplete record is submitted with PATCH. The
user-scoped query is shared by onboarding, My Profile, and the dashboard.

## Workspace loading and action feedback

The route boundary keeps the existing session skeleton mounted during session
restoration, the initial profile read, and required profile choices for the
resolved destination. Retry targets whichever required request failed. Resume
metadata stays a section-level request, and cached workspace data remains
visible during background refreshes.

A single Sonner toaster announces user-triggered outcomes across routes.
Validation and retry instructions stay on the corresponding screen. Resume
removal and discarding profile edits use the shared keyboard-accessible
confirmation dialog. Confirmed removal updates the resume cache before showing
success. Browser-managed navigation protection for unsaved edits remains active.

## API mapping

Paths below are relative to `/api/v1/`. The existing authenticated client
supplies Bearer credentials and handles access-token refresh.

| Feature | Endpoint | Method | Request | Response | Frontend |
|---|---|---|---|---|---|
| Register | `auth/register/` | POST | `full_name`, `email`, `password`, `confirm_password` | 201 with `success`, `message`, `user` | Existing signup |
| CSRF bootstrap | `auth/csrf/` | GET | Existing CSRF cookie when present | 200 with `csrfToken` and CSRF cookie | Existing auth service |
| Sign in | `auth/login/` | POST | `email`, `password`, CSRF header and cookie | 200 with `success`, `message`, `access`, `user` and refresh cookie | Existing auth service and shared workspace gate |
| Restore or renew | `auth/token/refresh/`, `auth/me/` | POST, GET | Refresh cookie and CSRF for POST, Bearer for GET | Renewed `access` and rotated cookie, or authenticated `user` | Existing startup and refresh flow |
| Sign out | `auth/logout/` | POST | Bearer, refresh cookie, CSRF header and cookie | 200 with `success`, `message`, expiry of refresh cookie | Existing auth service |
| Load onboarding choices | `onboarding/options/` | GET | None | 200 with `{success, options}`, including value and label pairs, roles grouped by domain, proficiencies, and suggestions | Live choices in wizard and editor |
| Read status and profile | `onboarding/profile/` | GET | None | 200 with `{success, completed, profile}`. New accounts get `false` and `null` | Shared workspace guard, wizard, profile, dashboard |
| Create student profile | `onboarding/profile/` | POST | Writable fields below | 201 with `{success, completed, profile}`. Validation or duplicate creation returns 400 | Final onboarding submission |
| Update student profile | `onboarding/profile/` | PATCH | Changed writable fields. A provided list replaces that list. | 200 with `{success, completed, profile}`. Invalid data returns 400. Missing profile returns 404. | Existing incomplete onboarding and My Profile edits |
| Document status | `onboarding/profile/` | GET | None | `profile.has_resume` and `profile.certificate_files_count` | Profile status and certificate count |
| Certificate management | See the certificate API mapping below | GET, POST, PATCH, DELETE as applicable | JSON certification names or multipart documents | Owner-scoped profile and document responses | Onboarding and My Profile |

DRF's validation response includes `errors` keyed by field, including
indexed errors for nested entries. Django's URL, view, serializer, and model
sources live under [apps/onboarding](../backend/apps/onboarding/). Schema and
Swagger routes are available under development settings.

## Resume management

Resume requests use the existing authenticated client. Paths below are relative
to `/api/v1/`.

| Feature | Endpoint | Method | Request | Response | Support |
|---|---|---|---|---|---|
| Upload during onboarding | `onboarding/resume/` | POST | Multipart with exactly one original file in the `file` field | 201 with `{success, has_resume: true, resume}` | Optional, including before a profile exists |
| Upload later | `onboarding/resume/` | POST | Same multipart request | Same 201 response for a first upload | My Profile |
| Read saved metadata | `onboarding/resume/` | GET | None | 200 with `{success, has_resume, resume}`. An absent resume returns `false` and `null`. | Both screens |
| View inline | — | — | — | The existing signed URL forces attachment disposition. | Requires a separate authorized preview contract |
| Download | `onboarding/resume/download/` | GET | None | 200 with `{success, url, expires_in: 300}`. Missing resume returns 404. | My Profile requests a fresh HTTPS URL per click |
| Replace | `onboarding/resume/` | POST | Same multipart request | 200 with the replacement metadata | My Profile and onboarding review |
| Remove | `onboarding/resume/` | DELETE | None | 200 with `{success, has_resume: false}`. Missing resume returns 404. | My Profile, with confirmation |

`resume` contains `original_filename`, `content_type`, `size_bytes`,
`uploaded_at` and `updated_at`. Django accepts PDF and DOCX up to
**5 MiB (5,242,880 bytes)**, checks the filename extension against file content,
and applies archive entry and uncompressed-size limits to DOCX files. The
frontend checks extension and size before upload. FormData carries the original
file and the browser supplies the multipart boundary.

Review includes a separate upload action and **Skip for now**. A failed upload
keeps the selected file available for retry and leaves onboarding completion
available. The profile JSON never includes the file. Resume writes update the
student-scoped metadata cache and refresh profile status. Successful replacement
and removal leave profile fields and the completion flag intact.

The Django adapter generates the object key for the authenticated account, uses
server-side S3 encryption, and issues an attachment URL that expires after five
minutes or earlier if its signing credentials expire. Download links and file
contents are held only for the current action. If a download link fails after
opening, request a fresh one from My Profile. Storage configuration stays on
the backend. Replacement writes the new object before switching the database
record. Removal and replacement attempt old-object cleanup after the database
change, so a storage cleanup failure can leave a private orphan. The resume
upload here is independent of the external ATS analyzer.

## Certifications and certificate files

A certification is an optional name in `OnboardingProfile.certifications`.
A certificate file is a separate `Certificate` row owned by the authenticated
user. The model has no relationship between a file and an individual name.
The UI therefore displays certification names and uploaded files separately.

| Feature | Endpoint relative to `/api/v1/` | Method | Request | Response and support |
|---|---|---|---|---|
| Read certification names | `onboarding/profile/` | GET | None | 200, `profile.certifications` and `profile.certificate_files_count` |
| Create certification names | `onboarding/profile/` | POST or PATCH | Optional JSON `certifications` array. POST creates the profile. PATCH changes the list on an existing profile. | 201 or 200 with the persisted profile |
| Edit or remove certification names | `onboarding/profile/` | PATCH | Entire revised `certifications` array, including `[]` to clear the list | 200 with the persisted profile. No individual name IDs. |
| Upload files | `onboarding/certificates/` | POST | One to five original files as repeated multipart `files` fields | 201, `{success, certificates}` for the created documents. Validation errors return 400. Storage errors return 503. |
| Read file metadata | `onboarding/certificates/` | GET | None | 200, `{success, count, certificates}`, scoped to the caller |
| Download | `onboarding/certificates/<certificate_id>/download/` | GET | UUID of the uploaded document | 200, `{success, url, expires_in: 300}`. Returns 404 for missing or foreign IDs. |
| Remove a file | `onboarding/certificates/<certificate_id>/` | DELETE | UUID of the uploaded document | 200, `{success: true}`. Returns 404 for missing or foreign IDs. |
| Link a file to a name, replace a file in place, or view it inline | — | — | — | Requires backend support. Download URLs use attachment disposition. |

| Field | Type and limits | Source |
|---|---|---|
| `certifications` | Optional array, up to 50 names of 200 characters each. Django normalizes whitespace and rejects case-insensitive duplicates. | Profile read/write |
| `certificate_files_count` | Read-only integer | Profile response |
| `id` | Read-only document UUID, used only for download and deletion | File metadata |
| `original_filename`, `content_type` | Cleaned display filename and server-detected MIME type | File metadata |
| `size_bytes`, `uploaded_at` | Integer byte count and upload timestamp | File metadata |

PDF, PNG and JPEG (`.jpg` or `.jpeg`) are accepted up to **5 MiB
(5,242,880 bytes) per file**. The limits are five files per request and 25
files per account. Django checks file signatures and rejects duplicate
contents within a batch or already stored for the account. A rejected batch
creates no document rows. File upload can occur before a profile exists and
does not determine onboarding completion.

The app sends each original file in FormData. Files and signed URLs stay out
of persistent browser storage. Downloads request a fresh HTTPS attachment
URL. The backend validates ownership, generates private keys, and requests
S3 server-side encryption. After deleting metadata, S3 cleanup is best effort.
Certification-name writes update the existing profile cache. File operations
update the account-scoped metadata cache and refresh the profile count.

Onboarding accepts optional certification names and file uploads in the
existing skills step. Uploads are confirmed separately from the final profile
save, and a student can skip files or retry a failed batch later. My Profile
has an editable certification-name list and a separate file list. Removing
names and removing documents use separate confirmation dialogs.

## Profile field mapping

Required refers to initial creation. PATCH may omit unchanged fields.

| Backend field | Type | Required or optional | Wizard step | My Profile | Access |
|---|---|---|---|---|---|
| `current_status`, `qualification`, `work_experience` | Backend choice strings | Required | Education | Education | Editable |
| `specialization` | String, max 150 | Required | Education | Education | Editable |
| `college` | String, max 200 | Optional | Education | Education | Editable |
| `career_domain`, `target_job_role`, `career_objective` | Backend choice strings. Role must belong to domain. | Required | Career goal | Career goal | Editable |
| `programming_languages`, `technical_skills` | Up to 50 objects per list with `name` (max 80) and a `proficiency` choice | Required arrays, may be empty | Existing skills | Existing skills | Editable |
| `tools_and_technologies` | Up to 50 unique strings, max 80 each | Required array, may be empty | Existing skills | Existing skills | Editable |
| `has_previous_projects` | Boolean | Required | Existing skills | Existing skills | Editable |
| `projects` | Up to 20 objects with `title` (max 150), `description` (max 2000), and optional `technologies_used` (up to 30 strings, max 80 each) | At least one when project experience is selected | Existing skills | Existing skills | Editable |
| `certifications` | Up to 50 unique strings, max 200 each | Optional | Existing skills | Certifications | Editable |
| `preparation_duration` | Backend choice string | Required | Learning preferences | Learning preferences | Editable |
| `full_name`, `email` | Account text and email | Server supplied | Account context | Overview | Read-only in this form |
| `completed` | Boolean | Server supplied | Authoritative gate | Overview | Read-only |
| `has_resume`, `certificate_files_count` | Boolean and integer | Server supplied | — | Overview | Read-only |
| `created_at`, `updated_at` | Timestamps | Server supplied | — | — | Not displayed or submitted |

The backend rejects ownership, completion and other read-only fields in
profile writes. It saves the profile and nested rows transactionally and
returns the authoritative record. Edited sections submit changed fields only.
The form preserves failed drafts in memory and refreshes the shared cache
with the server response. An auth session change prevents older save responses
from populating the new session's cache.

Job list/detail/search and resource list/search APIs already enforce completion
server-side. The React guard controls workspace navigation. If future
dashboard, assessment, or other student APIs require a completed profile,
their views need equivalent backend authorization. This integration does
not schedule resource collection or generate roadmaps or assessments.

## Local verification

Run these in `frontend/` with the approved local Django environment running
on port 8000. Use a synthetic account and an isolated development database.

```powershell
$env:VITE_API_BASE_URL = 'http://localhost:8000/api/v1'
npm.cmd run dev
npm.cmd run lint
```

For the production build, use the same-origin API setting and check the diff
from the repository root.

```powershell
$env:VITE_API_BASE_URL = '/api/v1'
npm.cmd run build
git diff --check
```
