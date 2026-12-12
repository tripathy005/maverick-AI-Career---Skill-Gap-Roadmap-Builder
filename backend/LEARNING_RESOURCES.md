# Learning resource collection

The Django management command reads completed onboarding profiles for active accounts and sends curated technical keywords to `apify/google-search-scraper`. It uses the user's role, career domain, proficiency, tools, objective, and preparation duration to plan the searches. Arbitrary custom text stays local. YouTube and course search results are processed separately. Returned URLs are validated against platform allowlists and are never fetched by the Django collector.

Apify accepts the search queries as newline-separated text. The collector waits for a successful run and reads the default dataset in pages. It consumes only `searchQuery.term` and `organicResults` with the original result title, description, and URL. Video playback and course enrollment are unverified. Difficulty and course pricing are inferred only from explicit result text, so either can be `unknown`. [Actor input schema](https://apify.com/apify/google-search-scraper/input-schema) · [Actor output examples](https://apify.com/apify/google-search-scraper#output) · [Apify run API](https://docs.apify.com/api/v2/actors-runs-post)

## Windows setup and commands

From `backend/`, activate the existing virtual environment and install the project requirements. The Apify adapter uses Python's standard HTTP library.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python manage.py check --settings=config.settings.development
python manage.py makemigrations --check --dry-run --settings=config.settings.development
python manage.py migrate learning_resources --settings=config.settings.development
```

Point the settings at the intended development database before running the migration. Configure the ignored backend `.env` with `APIFY_API_TOKEN`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_REGION_NAME`, and `AWS_S3_LEARNING_RESOURCES_PREFIX`. Use the AWS SDK credential chain and prefix-scoped S3 read/write permissions. The [S3 guide](DATASET_STORAGE.md) includes the exact storage-only smoke test, which creates one object and consumes no Apify credits.

Optional settings and defaults are listed below.

| Variable | Default |
| --- | --- |
| `APIFY_ACTOR_ID` | `apify/google-search-scraper` |
| `APIFY_COUNTRY_CODE` | `in` |
| `APIFY_LANGUAGE_CODE` | `en`, the Google interface language |
| `APIFY_ACTOR_TIMEOUT_SECONDS` | `120` |
| `APIFY_MAX_RESULTS_PER_QUERY` | `10` organic results consumed locally |
| `APIFY_MAX_CHARGE_USD` | `0.25` total ceiling across planned Actor calls |
| `LEARNING_RESOURCE_MIN_VIDEOS`, `LEARNING_RESOURCE_MIN_COURSES` | `5` each |
| `LEARNING_RESOURCE_MAX_QUERIES` | `200` distinct initial and fallback queries combined |

```powershell
python manage.py refresh_learning_resources --check-config --settings=config.settings.development
python manage.py refresh_learning_resources --dry-run --settings=config.settings.development
python manage.py refresh_learning_resources --dry-run --user-id 123 --settings=config.settings.development
python manage.py refresh_learning_resources --user-id 123 --settings=config.settings.development
python manage.py refresh_learning_resources --settings=config.settings.development
```

Replace `123` with an active test account ID that has completed onboarding. The configuration check verifies local values without validating credentials or permissions against AWS or Apify. Dry runs also read and count eligible profiles and planned searches. Neither mode calls Apify or writes to S3 or PostgreSQL. Both live modes consume Apify credits and can create S3 objects. A single-user run publishes for that account alone. Use the dry-run counts to estimate billed search pages, with at most one page per query. The Actor uses pay-per-event pricing, and the collector splits the configured ceiling across planned batches of up to 25 queries. [Actor pricing](https://apify.com/apify/google-search-scraper/pricing)

For a completed run, inspect `<prefix>/runs/<dataset UUID>/manifest.json` in the private bucket. Each listed object was downloaded and checked against its SHA-256 digest before PostgreSQL publication. The manifest identifies the dataset and schema versions, resource counts, validation time, expected object keys, and checksums. Objects contain normalized video or course metadata and ranked associations under opaque UUID keys. Bucket retention policies govern inactive and failed-run objects.

To recheck the active full dataset, run the following read-only command. It uses S3 read requests and no Apify credits. For an isolated run, replace `CollectionState.objects.get().active_run` with `CollectionRun.objects.get(pk='DATASET-UUID')` and include `CollectionRun` in the import.

```powershell
python manage.py shell --settings=config.settings.development -c "from apps.learning_resources.models import CollectionState; from common.dataset_storage import DatasetStorage; r=CollectionState.objects.get().active_run; s=DatasetStorage.from_environment(require_credentials=True); m=s.get_verified_json(r.pk,'manifest.json',r.manifest_checksum); prefix=s.object_key(r.pk,'manifest.json').removesuffix('manifest.json'); verified=[s.get_verified_json(r.pk,key.removeprefix(prefix),digest) for key,digest in m['objects'].items()]; print(f'Verified {len(verified)} dataset objects')"
```

## Read recommendations in Postman

Use the existing login endpoint to obtain an access token and send `Authorization: Bearer <access-token>` and `Accept: application/json`. Requests have no body.

```http
GET /api/v1/resources/recommendations/
GET /api/v1/resources/videos/?difficulty=beginner&skill=Python
GET /api/v1/resources/courses/?pricing=free
```

Responses include `status`, `dataset_version`, `last_successful_refresh`, `stale`, and DRF pagination fields. Each result includes a stable UUID, resource type, canonical URL, metadata, and matched skills. A user without a successful run receives `pending` or `insufficient_resources` and an empty result list. An older successful result remains available if refresh fails. A profile update sets `stale: true` on earlier recommendations until a successful refresh.

Publication is fenced by a database lease. The command refuses overlapping runs and can recover an expired lease after interruption. A full run switches all affected profile references and the global active dataset in one transaction. A single-user run only switches that user's reference. Existing dataset versions are retained. A changed or deactivated profile causes the publication to fail, preserving previous references. Playlists are supplementary and never count toward the minimum of five individual videos.
