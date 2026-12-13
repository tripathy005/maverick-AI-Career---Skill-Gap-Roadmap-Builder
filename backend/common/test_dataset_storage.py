import base64
import hashlib
import io
from unittest.mock import Mock, patch
from uuid import uuid4

from botocore.exceptions import ClientError
from django.test import SimpleTestCase

from .dataset_storage import DatasetStorage, DatasetStorageError


class DatasetStorageTests(SimpleTestCase):
    def setUp(self):
        self.client = Mock()
        self.run_id = uuid4()
        self.store = DatasetStorage(self.client, "private-test-bucket", "learning-resources/")

    def test_configures_regional_client_with_bounded_network_operations(self):
        config = {
            "AWS_STORAGE_BUCKET_NAME": "private-test-bucket",
            "AWS_S3_REGION_NAME": "ap-south-1",
            "AWS_S3_LEARNING_RESOURCES_PREFIX": "learning-resources/",
        }
        with patch.dict("os.environ", config, clear=True), patch("common.dataset_storage.boto3.client") as client:
            store = DatasetStorage.from_environment()
        self.assertEqual(store.bucket, "private-test-bucket")
        self.assertEqual(store.prefix, "learning-resources")
        settings = client.call_args.kwargs
        self.assertEqual(client.call_args.args, ("s3",))
        self.assertEqual(settings["region_name"], "ap-south-1")
        self.assertTrue(settings["config"].ignore_configured_endpoint_urls)
        self.assertEqual(settings["config"].retries["total_max_attempts"], 3)
        self.assertEqual(settings["config"].connect_timeout, 5)
        self.assertEqual(settings["config"].read_timeout, 10)

    def test_rejects_missing_configuration_before_initializing_client(self):
        with patch.dict("os.environ", {}, clear=True), patch("common.dataset_storage.boto3.client") as client:
            with self.assertRaisesMessage(DatasetStorageError, "bucket, region, and prefix"):
                DatasetStorage.from_environment()
        client.assert_not_called()

    def test_conditional_upload_and_verified_read_use_same_versioned_key(self):
        document = {"version": 1, "videos": []}
        digest = self.store.put_json(self.run_id, "resources/videos.json", document)
        upload = self.client.put_object.call_args.kwargs
        payload = upload["Body"]
        self.assertEqual(upload["Key"], f"learning-resources/runs/{self.run_id}/resources/videos.json")
        self.assertEqual(upload["IfNoneMatch"], "*")
        self.assertNotIn("ACL", upload)
        self.assertEqual(upload["ChecksumSHA256"], base64.b64encode(bytes.fromhex(digest)).decode("ascii"))
        body = io.BytesIO(payload)
        self.client.get_object.return_value = {"Body": body, "ContentLength": len(payload)}
        self.assertEqual(self.store.get_verified_json(self.run_id, "resources/videos.json", digest), document)
        self.client.get_object.assert_called_once_with(Bucket=upload["Bucket"], Key=upload["Key"])
        self.assertTrue(body.closed)

    def test_rejects_unsafe_paths_and_invalid_json_before_upload(self):
        for path in ("../manifest.json", "/manifest.json", "resources//videos.json", "manifest.html"):
            with self.subTest(path=path), self.assertRaises(DatasetStorageError):
                self.store.put_json(self.run_id, path, {})
        with self.assertRaises(DatasetStorageError):
            self.store.put_json(self.run_id, "manifest.json", {"rating": float("nan")})
        self.client.put_object.assert_not_called()

    def test_rejects_missing_corrupted_and_invalid_objects(self):
        self.client.get_object.side_effect = ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        with self.assertRaisesMessage(DatasetStorageError, "Could not read"):
            self.store.get_verified_json(self.run_id, "manifest.json", "0" * 64)
        self.client.get_object.side_effect = None
        for payload, digest, message in (
            (b"{}", "0" * 64, "checksum verification failed"),
            (b"invalid", hashlib.sha256(b"invalid").hexdigest(), "invalid JSON"),
        ):
            with self.subTest(message=message):
                self.client.get_object.return_value = {"Body": io.BytesIO(payload), "ContentLength": len(payload)}
                with self.assertRaisesMessage(DatasetStorageError, message):
                    self.store.get_verified_json(self.run_id, "manifest.json", digest)

    def test_sanitizes_upload_denials_and_overwrite_conflicts(self):
        for code in ("AccessDenied", "PreconditionFailed"):
            with self.subTest(code=code):
                self.client.put_object.side_effect = ClientError(
                    {"Error": {"Code": code, "Message": "private AWS diagnostic"}}, "PutObject",
                )
                with self.assertRaises(DatasetStorageError) as error:
                    self.store.put_json(self.run_id, "manifest.json", {})
                self.assertEqual(str(error.exception), "Could not upload the dataset object.")
