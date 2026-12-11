import io
import json
from datetime import timedelta
from io import StringIO
from time import monotonic
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from botocore.exceptions import ClientError
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.onboarding.models import Knowledge, OnboardingProfile

from .collection import start_run
from .models import CollectionRun, CollectionState, ProfilePublication, Resource, ResourceSnapshot
from .normalization import normalize_result
from .provider import ApifyGoogleSearch, CollectionConfig, CollectionError

ENV = {
    "APIFY_API_TOKEN": "test-token",
    "AWS_STORAGE_BUCKET_NAME": "private-test-bucket",
    "AWS_S3_REGION_NAME": "ap-south-1",
    "AWS_S3_LEARNING_RESOURCES_PREFIX": "learning-resources-test/",
}


def organic(url, title, description="A tutorial for building practical skills."):
    return {"url": url, "title": title, "description": description, "type": "organic"}


def response(data):
    return io.BytesIO(json.dumps(data).encode())


class ApifyFixture:
    def __init__(self):
        self.queries = []
        self.starts = []
        self.videos = 5
        self.courses = 5
        self.poll = False
        self.failed = False
        self.on_start = None

    def open(self, request, timeout):
        self.queries.append((request, timeout))
        url = urlsplit(request.full_url)
        if url.path.endswith("/runs"):
            if self.on_start:
                self.on_start()
            payload = json.loads(request.data)
            self.starts.append((payload, parse_qs(url.query)))
            index = len(self.starts)
            status = "FAILED" if self.failed else "RUNNING" if self.poll else "SUCCEEDED"
            return response({"data": {"id": f"run{index}", "status": status, "defaultDatasetId": f"dataset{index}"}})
        if "/actor-runs/" in url.path:
            index = url.path.rsplit("run", 1)[1]
            return response({"data": {"status": "SUCCEEDED", "defaultDatasetId": f"dataset{index}"}})
        index = int(url.path.split("/")[-2].removeprefix("dataset"))
        parameters = parse_qs(url.query)
        offset, limit = int(parameters["offset"][0]), int(parameters["limit"][0])
        records = []
        for term in self.starts[index - 1][0]["queries"].splitlines():
            skill, prefix = ("Python", "py") if "Python " in term else ("Figma", "fg") if "Figma " in term else ("", "")
            organic_results = []
            if skill and "site:youtube.com" in term:
                level = "intermediate" if skill == "Python" else "beginner"
                organic_results = [
                    organic(f"https://www.youtube.com/watch?v={prefix}{n:09}", f"{skill} {level} tutorial {n}")
                    for n in range(self.videos)
                ]
                organic_results.extend([
                    organic(f"https://youtu.be/{prefix}000000000", f"{skill} {level} tutorial duplicate"),
                    organic("https://www.youtube.com/playlist?list=PLabcdefghijk", f"{skill} tutorial playlist"),
                    organic("https://www.youtube.com/watch?v=INVALID0000", "Unrelated music video", "Listen now"),
                    organic("https://127.0.0.1/watch?v=aaaaaaaaaaa", f"{skill} tutorial"),
                ])
            elif skill:
                organic_results = [
                    organic(f"https://www.udemy.com/course/{prefix}-course-{n}/?tracking=1", f"{skill} beginner course {n}")
                    for n in range(self.courses)
                ]
            records.append({
                "searchQuery": {"term": term, "page": 1, "type": "SEARCH"},
                "organicResults": organic_results,
                "paidResults": [organic("https://www.udemy.com/course/ad/", "Python beginner course advertisement")],
            })
        return response(records[offset:offset + limit])


class PipelineTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.enterContext(patch.dict("os.environ", ENV, clear=False))
        self.apify = ApifyFixture()
        self.enterContext(patch("apps.learning_resources.provider.build_opener", return_value=Mock(open=self.apify.open)))
        self.enterContext(patch("apps.learning_resources.provider.sleep"))
        self.aws = Mock()
        self.objects = {}
        self.aws.put_object.side_effect = self.upload
        self.aws.get_object.side_effect = self.download
        self.session = self.enterContext(patch("common.dataset_storage.boto3.Session")).return_value
        self.session.client.return_value = self.aws
        self.backend = self.profile("backend", "software_development", "backend_developer", "Python", "intermediate")
        self.designer = self.profile("designer", "ui_ux_design", "ux_designer", "Figma", "beginner")

    def profile(self, username, domain, role, skill, proficiency):
        user = get_user_model().objects.create_user(username=username, email=f"{username}@private.example")
        profile = OnboardingProfile.objects.create(
            user=user, current_status="student", qualification="mca", specialization="Computer Applications",
            college="Private College", work_experience="none", career_domain=domain, target_job_role=role,
            career_objective="first_job", preparation_duration="6_months",
            has_previous_projects=False, completed=True,
        )
        for name in (skill, "Private Person private@example.org"):
            Knowledge.objects.create(profile=profile, category=Knowledge.Category.SKILL, name=name,
                                     normalized_name=name.casefold(), proficiency=proficiency)
        return profile

    def upload(self, **kwargs):
        self.assertNotIn("ACL", kwargs)
        self.assertEqual(kwargs["IfNoneMatch"], "*")
        self.assertNotIn(kwargs["Key"], self.objects)
        self.objects[kwargs["Key"]] = kwargs["Body"]
        return {}

    def download(self, **kwargs):
        payload = self.objects[kwargs["Key"]]
        return {"Body": io.BytesIO(payload), "ContentLength": len(payload)}

    def run_collection(self, **kwargs):
        stdout = StringIO()
        call_command("refresh_learning_resources", stdout=stdout, **kwargs)
        return stdout.getvalue()

    def recommendations(self, profile, route="learning-recommendations", **params):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(profile.user).access_token}")
        result = client.get(reverse(route), params)
        self.assertEqual(result.status_code, 200)
        return result.json()

    def test_end_to_end_two_profiles_and_verified_private_objects(self):
        self.apify.poll = True
        self.run_collection()
        run = CollectionState.objects.get().active_run
        self.assertEqual(run.status, CollectionRun.Status.PUBLISHED)
        manifest = json.loads(next(value for key, value in self.objects.items() if key.endswith("/manifest.json")))
        self.assertEqual(manifest["dataset_version"], str(run.pk))
        self.assertEqual(set(manifest["objects"]), {key for key in self.objects if not key.endswith("/manifest.json")})
        self.assertEqual(len(manifest["objects"]), 6)
        self.assertEqual(self.aws.get_object.call_count, 7)
        self.assertEqual(manifest["profile_count"], 2)
        self.assertEqual([entry["individual_video_count"] for entry in manifest["coverage"]], [5, 5])
        payload, options = self.apify.starts[0]
        self.assertIn("Python Backend Developer intermediate", payload["queries"])
        self.assertIn("Figma UX Designer beginner", payload["queries"])
        self.assertNotIn("Private", payload["queries"])
        self.assertNotIn("@", payload["queries"])
        self.assertEqual(payload["maxPagesPerQuery"], 1)
        self.assertEqual(options["maxTotalChargeUsd"], ["0.1250"])
        self.assertEqual(self.apify.queries[0][0].get_header("Authorization"), "Bearer test-token")
        videos = self.recommendations(self.backend, "learning-videos", skill="python", difficulty="intermediate")
        all_videos = self.recommendations(self.backend, "learning-videos")
        courses = self.recommendations(self.designer, "learning-courses", pricing="unknown")
        self.assertEqual(videos["count"], 5)
        self.assertTrue(all(item["availability"] == "unknown" and item["channel"] is None for item in videos["results"]))
        self.assertEqual(len({item["id"] for item in videos["results"]}), 5)
        self.assertEqual(all_videos["count"], 6)
        self.assertEqual(courses["count"], 5)
        self.assertTrue(all(item["type"] == "course" and "Figma" in item["title"] for item in courses["results"]))
        self.assertNotIn("learning-resources-test", json.dumps(courses))
        self.assertEqual(self.recommendations(self.backend, "learning-courses", skill="Figma")["count"], 0)
        self.assertEqual(self.recommendations(self.backend, user_id=self.designer.user_id)["dataset_version"], str(run.pk))
        self.assertEqual(APIClient().get(reverse("learning-videos")).status_code, 401)
        identities = {item["id"] for item in videos["results"]}
        self.run_collection(user_id=self.backend.user_id)
        self.assertEqual(CollectionState.objects.get().active_run_id, run.pk)
        self.assertEqual(self.recommendations(self.designer)["dataset_version"], str(run.pk))
        self.assertEqual(identities, {item["id"] for item in self.recommendations(
            self.backend, "learning-videos", difficulty="intermediate",
        )["results"]})
        self.assertEqual(Resource.objects.filter(platform="youtube", external_id="py000000000").count(), 1)

    def test_flags_stale_profiles_and_refuses_to_publish_a_changed_profile(self):
        self.run_collection()
        previous = self.recommendations(self.backend)["dataset_version"]
        def change_profile(**kwargs):
            OnboardingProfile.objects.filter(pk=self.backend.pk).update(updated_at=timezone.now() + timedelta(seconds=1))
            return self.upload(**kwargs)
        self.aws.put_object.side_effect = change_profile
        with self.assertRaisesMessage(CommandError, "changed during collection"):
            self.run_collection()
        result = self.recommendations(self.backend)
        self.assertEqual(result["dataset_version"], previous)
        self.assertTrue(result["stale"])

    def test_previous_data_survives_provider_storage_and_database_failures(self):
        self.run_collection()
        previous = self.recommendations(self.backend)["dataset_version"]
        self.apify.failed = True
        with self.assertRaisesMessage(CommandError, "did not complete"):
            self.run_collection()
        self.assertEqual(self.recommendations(self.backend)["dataset_version"], previous)
        self.apify.failed = False

        def denied(**kwargs):
            self.assertEqual(self.recommendations(self.backend)["dataset_version"], previous)
            raise ClientError({"Error": {"Code": "AccessDenied", "Message": "private path"}}, "PutObject")
        self.aws.put_object.side_effect = denied
        with self.assertRaisesMessage(CommandError, "Staged S3 upload"):
            self.run_collection()
        self.assertEqual(self.recommendations(self.backend)["dataset_version"], previous)
        self.aws.put_object.side_effect = self.upload

        for failure in ("checksum", "missing"):
            def failed_read(**kwargs):
                if failure == "checksum":
                    return {"Body": io.BytesIO(b"{}"), "ContentLength": 2}
                raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
            self.aws.get_object.side_effect = failed_read
            with self.assertRaisesMessage(CommandError, "Staged S3 upload"):
                self.run_collection()
            self.assertEqual(self.recommendations(self.backend)["dataset_version"], previous)
        self.aws.get_object.side_effect = self.download

        with patch("apps.learning_resources.collection.ProfilePublication.objects.update_or_create",
                   side_effect=IntegrityError("private database details")):
            with self.assertRaisesMessage(CommandError, "database operation failed"):
                self.run_collection()
        self.assertEqual(self.recommendations(self.backend)["dataset_version"], previous)
        self.assertFalse(ResourceSnapshot.objects.exclude(run_id=previous).exists())
        self.assertEqual(ProfilePublication.objects.count(), 2)

    def test_dry_run_coverage_and_overlap(self):
        self.assertIn("eligible profiles", self.run_collection(dry_run=True))
        self.assertFalse(self.apify.starts)
        self.session.get_credentials.assert_not_called()
        self.aws.put_object.assert_not_called()
        self.assertEqual(self.recommendations(self.backend)["status"], "pending")
        self.apify.videos = 4
        with self.assertRaisesMessage(CommandError, "lacked enough"):
            self.run_collection(user_id=self.backend.user_id)
        self.assertGreater(len(self.apify.starts), 1)
        self.assertEqual(self.recommendations(self.backend)["status"], "insufficient_resources")
        self.assertEqual(self.recommendations(self.designer)["status"], "pending")
        self.apify.videos, self.apify.courses = 5, 4
        with self.assertRaisesMessage(CommandError, "lacked enough"):
            self.run_collection(user_id=self.backend.user_id)
        self.aws.put_object.assert_not_called()
        run = start_run(False)
        with self.assertRaisesMessage(CommandError, "already running"):
            self.run_collection()
        self.assertEqual(CollectionState.objects.get().lease_owner, run.pk)

    def test_missing_configuration_does_not_touch_external_services(self):
        for variable in ("APIFY_API_TOKEN", "AWS_STORAGE_BUCKET_NAME"):
            with patch.dict("os.environ", {variable: ""}):
                with self.assertRaises(CommandError):
                    self.run_collection(check_config=True)
        self.session.get_credentials.return_value = None
        with self.assertRaisesMessage(CommandError, "Configure AWS credentials"):
            self.run_collection(user_id=self.backend.user_id)
        self.assertFalse(CollectionRun.objects.exists())
        self.assertFalse(self.apify.starts)
        self.aws.put_object.assert_not_called()

    def test_reuses_previous_matches_and_switches_only_after_verified_uploads(self):
        self.run_collection()
        previous = self.recommendations(self.backend)["dataset_version"]
        previous_ids = {item["id"] for item in self.recommendations(self.backend)["results"]}
        observed = []

        def observe_active():
            observed.append(self.recommendations(self.backend)["dataset_version"])

        def staged_write(**kwargs):
            observe_active()
            return self.upload(**kwargs)

        self.apify.on_start = observe_active
        self.apify.videos = self.apify.courses = 0
        self.aws.put_object.side_effect = staged_write
        self.run_collection(user_id=self.backend.user_id)
        refreshed = self.recommendations(self.backend)
        self.assertEqual(observed, [previous] * len(observed))
        self.assertGreater(len(observed), 2)
        self.assertNotEqual(refreshed["dataset_version"], previous)
        self.assertEqual({item["id"] for item in refreshed["results"]}, previous_ids)

    def test_expired_interrupted_lease_does_not_change_previous_publication(self):
        self.run_collection()
        previous = self.recommendations(self.backend)["dataset_version"]
        interrupted = start_run(False)
        CollectionState.objects.update(lease_until=timezone.now() - timedelta(seconds=1))
        successor = start_run(False)
        interrupted.refresh_from_db()
        self.assertEqual(interrupted.failure_code, "interrupted")
        self.assertEqual(self.recommendations(self.backend)["dataset_version"], previous)
        self.assertEqual(CollectionState.objects.get().lease_owner, successor.pk)


class ProviderTests(SimpleTestCase):
    def make_provider(self):
        with patch.dict("os.environ", ENV):
            return ApifyGoogleSearch(CollectionConfig.from_environment(), monotonic() + 60)

    @patch("apps.learning_resources.provider.sleep")
    def test_rate_limit_retries_then_returns_data(self, sleep):
        provider = self.make_provider()
        provider.opener = Mock()
        provider.opener.open.side_effect = [HTTPError("", 429, "", {"Retry-After": "2"}, None), response([])]
        self.assertEqual(provider.request("datasets/test/items"), [])
        sleep.assert_called_once_with(2)

    @patch("apps.learning_resources.provider.sleep")
    def test_network_timeouts_are_bounded_and_actor_start_is_not_replayed(self, _):
        provider = self.make_provider()
        provider.opener = Mock()
        provider.opener.open.side_effect = URLError(TimeoutError("private details"))
        with self.assertRaises(CollectionError):
            provider.request("datasets/test/items")
        self.assertEqual(provider.opener.open.call_count, 3)
        provider.opener.reset_mock()
        with self.assertRaises(CollectionError):
            provider.request("acts/apify~google-search-scraper/runs", payload={"queries": "test"})
        self.assertEqual(provider.opener.open.call_count, 1)

    def test_invalid_credentials_malformed_records_and_empty_dataset(self):
        provider = self.make_provider()
        provider.opener = Mock()
        provider.opener.open.side_effect = HTTPError("", 401, "private info", {}, None)
        with self.assertRaisesMessage(CollectionError, "rejected the configured credentials"):
            provider.request("datasets/test/items")
        provider.opener.open.side_effect = None
        provider.opener.open.return_value = response([{"searchQuery": {"term": "test"}}])
        with self.assertRaises(CollectionError):
            provider.organic_results("dataset1", ["test"])
        provider.opener.open.return_value = response([])
        self.assertEqual(provider.organic_results("dataset1", ["test"]), {"test": []})

    def test_normalization_rejects_unsafe_urls_and_uses_explicit_pricing_evidence(self):
        for url in ("https://localhost/course/python", "https://udemy.com.evil.test/course/python",
                    "https://udemy.com@127.0.0.1/course/python", "javascript:alert(1)",
                    "https://www.youtube.com/@channel"):
            for kind in ("course", "video"):
                self.assertIsNone(normalize_result(organic(url, "Python course"), kind, "now"))
        url = "https://www.udemy.com/course/python/?track=a"
        free = normalize_result(organic(url, "<b>Python free course</b>"), "course", "now")
        paid = normalize_result(organic(url, "Python paid course"), "course", "now")
        trial = normalize_result(organic(url, "Python free course", "Free trial"), "course", "now")
        self.assertEqual([item.metadata["pricing"] for item in (free, paid, trial)], ["free", "paid", "unknown"])
        self.assertEqual(free.metadata["title"], "Python free course")
        self.assertEqual(free.url, "https://www.udemy.com/course/python")
