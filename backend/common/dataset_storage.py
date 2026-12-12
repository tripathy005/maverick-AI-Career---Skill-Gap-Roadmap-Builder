import base64
import hashlib
import hmac
import json
import os
import re
from contextlib import closing
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

MAX_JSON_BYTES = 32 * 1024 * 1024
KEY_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*")


class DatasetStorageError(Exception):
    """Sanitized error for callers of the dataset storage adapter."""


def validate_path(path):
    if len(path) > 512 or not all(KEY_SEGMENT.fullmatch(part) for part in path.split("/")):
        raise DatasetStorageError("Invalid dataset object path.")


class DatasetStorage:
    def __init__(self, client, bucket, prefix):
        self.client = client
        self.bucket = bucket
        self.prefix = prefix.removesuffix("/")
        validate_path(self.prefix)

    @classmethod
    def environment_settings(cls):
        bucket = os.environ.get("AWS_STORAGE_BUCKET_NAME", "").strip()
        region = os.environ.get("AWS_S3_REGION_NAME", "").strip()
        prefix = os.environ.get("AWS_S3_LEARNING_RESOURCES_PREFIX", "").strip()
        if not all((bucket, region, prefix)):
            raise DatasetStorageError("Configure the dataset S3 bucket, region, and prefix.")
        validate_path(prefix.removesuffix("/"))
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket):
            raise DatasetStorageError("Invalid dataset S3 bucket name.")
        if not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)+-[0-9]+", region):
            raise DatasetStorageError("Invalid dataset S3 region.")
        return bucket, region, prefix

    @classmethod
    def from_environment(cls, *, require_credentials=False):
        bucket, region, prefix = cls.environment_settings()
        try:
            client_factory = boto3.client
            if require_credentials:
                session = boto3.Session()
                credentials = session.get_credentials()
                if credentials is None:
                    raise DatasetStorageError("Configure AWS credentials for the private dataset bucket.")
                credentials.get_frozen_credentials()
                client_factory = session.client
            client = client_factory(
                "s3",
                region_name=region,
                config=Config(
                    connect_timeout=5,
                    read_timeout=10,
                    retries={"mode": "standard", "total_max_attempts": 3},
                    ignore_configured_endpoint_urls=True,
                ),
            )
        except (BotoCoreError, ClientError, OSError, ValueError):
            raise DatasetStorageError("Could not initialize the dataset S3 client.") from None
        return cls(client, bucket, prefix)

    def object_key(self, run_id, path):
        if not isinstance(run_id, UUID) or not path.endswith(".json"):
            raise DatasetStorageError("Expected a run UUID and a JSON object path.")
        validate_path(path)
        return f"{self.prefix}/runs/{run_id}/{path}"

    def put_json(self, run_id, path, document):
        key = self.object_key(run_id, path)
        try:
            payload = json.dumps(
                document, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, RecursionError):
            raise DatasetStorageError("Invalid dataset JSON document.") from None
        if len(payload) > MAX_JSON_BYTES:
            raise DatasetStorageError("Dataset JSON exceeds the object size limit.")
        digest = hashlib.sha256(payload)
        try:
            self.client.put_object(
                Bucket=self.bucket, Key=key, Body=payload, ContentType="application/json",
                IfNoneMatch="*", ChecksumSHA256=base64.b64encode(digest.digest()).decode("ascii"),
            )
        except (BotoCoreError, ClientError, OSError):
            raise DatasetStorageError("Could not upload the dataset object.") from None
        return digest.hexdigest()

    def get_verified_json(self, run_id, path, expected_sha256):
        key = self.object_key(run_id, path)
        if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
            raise DatasetStorageError("Invalid expected dataset checksum.")
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
            with closing(response["Body"]) as body:
                if response["ContentLength"] > MAX_JSON_BYTES:
                    raise DatasetStorageError("Dataset JSON exceeds the object size limit.")
                payload = body.read(MAX_JSON_BYTES + 1)
        except (BotoCoreError, ClientError, OSError):
            raise DatasetStorageError("Could not read the dataset object.") from None
        if len(payload) > MAX_JSON_BYTES or not hmac.compare_digest(hashlib.sha256(payload).hexdigest(), expected_sha256):
            raise DatasetStorageError("Dataset object checksum verification failed.")
        try:
            return json.loads(payload)
        except (ValueError, RecursionError):
            raise DatasetStorageError("Stored dataset object contains invalid JSON.") from None
