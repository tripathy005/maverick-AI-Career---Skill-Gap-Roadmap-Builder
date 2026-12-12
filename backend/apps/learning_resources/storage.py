import os

from django.conf import settings

from common.dataset_storage import DatasetStorage

from .provider import CollectionError


def configured_storage(*, validate_only=False):
    mode = os.environ.get("LEARNING_RESOURCE_STORAGE_MODE", "s3").strip()
    if mode == "database" and getattr(settings, "LEARNING_RESOURCE_ALLOW_DATABASE_ONLY", False):
        return None
    if mode != "s3":
        raise CollectionError("configuration", "Select s3 or use database mode with development settings.")
    if validate_only:
        DatasetStorage.environment_settings()
        return "s3"
    return DatasetStorage.from_environment(require_credentials=True)
