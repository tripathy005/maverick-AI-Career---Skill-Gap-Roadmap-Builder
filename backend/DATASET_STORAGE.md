# Private dataset storage

> **Not used by the application.** Learning resources and jobs are stored only in PostgreSQL. This adapter is kept only as a standalone utility, and user uploads use `apps/onboarding/storage.py`.

`common.dataset_storage.DatasetStorage` is a standalone S3 adapter. It can write and verify individual versioned JSON objects. Django's configured storage backends are unchanged. This checkout has no scraper command or publication pipeline to call the adapter.

## Development configuration

Use an approved private development bucket and a dedicated development prefix. Keep S3 Block Public Access enabled and preserve the bucket's encryption and retention policies. Grant only `s3:PutObject` and `s3:GetObject` within the approved prefix, plus applicable key permissions if the bucket uses a customer-managed KMS key. The adapter does not send an ACL.

Set `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_REGION_NAME`, and `AWS_S3_LEARNING_RESOURCES_PREFIX` in the ignored backend `.env`. Boto3 uses its standard credential chain, such as `AWS_PROFILE` in a local shell or `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_SESSION_TOKEN` for temporary credentials. [Boto3 credential lookup](https://docs.aws.amazon.com/boto3/latest/guide/credentials.html)

## Commands

Run from `backend/`. The first block uses the existing virtual environment and does not contact S3.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python manage.py check --settings=config.settings.development
python manage.py test common.test_dataset_storage --settings=config.settings.development
```

After approval to write into the configured development prefix, use the following smoke test. It creates one versioned JSON object, reads it back, and verifies the downloaded bytes against the original SHA-256 digest. It consumes S3 requests and leaves the object under `<prefix>/runs/<uuid>/smoke.json` for the bucket's retention policy. It uses no scraper credits.

```powershell
python manage.py shell --settings=config.settings.development -c "from uuid import uuid4; from common.dataset_storage import DatasetStorage; s = DatasetStorage.from_environment(); run = uuid4(); digest = s.put_json(run, 'smoke.json', {'schema_version': 1, 'smoke_test': True}); assert s.get_verified_json(run, 'smoke.json', digest) == {'schema_version': 1, 'smoke_test': True}; print('S3 smoke test passed')"
```

The adapter uses conditional writes to prevent replacing existing keys. The learning resource publisher verifies the manifest and staged objects before switching the database's active dataset reference. PostgreSQL serves recommendation reads in both collection modes. [S3 conditional writes and checksums](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/put_object.html)
