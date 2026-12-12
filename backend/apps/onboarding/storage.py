import base64
import hashlib
import os
import re

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from common.dataset_storage import KEY_SEGMENT, validate_path

PRESIGNED_URL_SECONDS = 300


class DocumentStorageError(Exception):
    """Sanitized error for callers of the private user-document storage adapter."""


class DocumentStorage:
    """Private S3 storage for user uploads (resumes, certificates).

    Objects are written with server-side encryption and are only ever exposed
    through short-lived presigned URLs created after an ownership check.
    """

    def __init__(self, client, bucket, prefix):
        self.client = client
        self.bucket = bucket
        self.prefix = prefix.removesuffix("/")
        validate_path(self.prefix)

    @classmethod
    def from_environment(cls):
        bucket = os.environ.get("AWS_STORAGE_BUCKET_NAME", "").strip()
        region = os.environ.get("AWS_S3_REGION_NAME", "").strip()
        prefix = os.environ.get("AWS_S3_USER_DOCUMENTS_PREFIX", "").strip().removesuffix("/")
        if not all((bucket, region, prefix)):
            raise DocumentStorageError("Configure the document S3 bucket, region, and prefix.")
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket):
            raise DocumentStorageError("Invalid document S3 bucket name.")
        if not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)+-[0-9]+", region):
            raise DocumentStorageError("Invalid document S3 region.")
        try:
            validate_path(prefix)
            client = boto3.client(
                "s3",
                region_name=region,
                config=Config(
                    connect_timeout=5,
                    read_timeout=15,
                    retries={"mode": "standard", "total_max_attempts": 3},
                    signature_version="s3v4",
                    ignore_configured_endpoint_urls=True,
                ),
            )
        except Exception:
            raise DocumentStorageError("Could not initialize the document S3 client.") from None
        return cls(client, bucket, prefix)

    def object_key(self, user_id, kind, name):
        """Build a server-controlled key. `name` is a generated UUID plus extension."""
        if not isinstance(user_id, int) or kind not in {"resume", "certificates"} or not KEY_SEGMENT.fullmatch(name):
            raise DocumentStorageError("Invalid document object path.")
        return f"{self.prefix}/users/{user_id}/{kind}/{name}"

    def put(self, key, body, content_type):
        digest = hashlib.sha256(body).digest()
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=body,
                ContentType=content_type,
                ServerSideEncryption="AES256",
                IfNoneMatch="*",
                ChecksumSHA256=base64.b64encode(digest).decode("ascii"),
            )
        except (BotoCoreError, ClientError, OSError):
            raise DocumentStorageError("Could not upload the document.") from None

    def delete(self, key):
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except (BotoCoreError, ClientError, OSError):
            raise DocumentStorageError("Could not delete the document.") from None

    def presigned_download_url(self, key, download_name):
        safe_name = re.sub(r"[^A-Za-z0-9._ -]", "_", download_name)[:150] or "document"
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": key,
                    "ResponseContentDisposition": f'attachment; filename="{safe_name}"',
                },
                ExpiresIn=PRESIGNED_URL_SECONDS,
            )
        except (BotoCoreError, ClientError, OSError):
            raise DocumentStorageError("Could not create a download link.") from None


def get_document_storage():
    return DocumentStorage.from_environment()
