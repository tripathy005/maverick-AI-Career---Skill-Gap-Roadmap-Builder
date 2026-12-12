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
from django.db import IntegrityError, connection
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.onboarding.models import Knowledge, OnboardingProfile

from .collection import eligible_profiles, start_run
from .models import (
    CollectionRequest, CollectionRun, CollectionState, ProfilePublication, Resource, ResourceSnapshot,
    RoleResource, SearchSubscription, SkillResource,
)
from .normalization import normalize_result
from .provider import ApifyGoogleSearch, CollectionConfig, CollectionError

ENV = {
    "APIFY_API_TOKEN": "test-token",
    "LEARNING_RESOURCE_STORAGE_MODE": "s3",
    "LEARNING_RESOURCE_MIN_VIDEOS": "5",
    "LEARNING_RESOURCE_MIN_COURSES": "5",
    "LEARNING_RESOURCE_MAX_QUERIES": "200",
    "LEARNING_RESOURCE_SEARCH_USER_LIMIT": "3",
    "LEARNING_RESOURCE_SEARCH_GLOBAL_LIMIT": "20",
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
        self.video_level = "intermediate"
        self.video_metadata = {}
        self.course_fixture = None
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
                level = self.video_level if skill == "Python" else "beginner"
                organic_results = [
                    {**organic(f"https://www.youtube.com/watch?v={prefix}{n:09}", f"{skill} {level} tutorial {n}"),
                     **self.video_metadata}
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
                if self.course_fixture and skill == "Python":
                    organic_results.insert(0, self.course_fixture)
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

    def client_for(self, profile):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(profile.user).access_token}")
        return client

    def recommendations(self, profile, route="learning-recommendations", **params):
        result = self.client_for(profile).get(reverse(route), params)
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
        self.assertEqual(payload["aiModeSearch"], {"enableAiMode": False})
        self.assertEqual(payload["websiteContentScraper"], {"enable": False})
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

    def test_database_collection_groups_equivalent_profiles_and_reuses_for_new_accounts(self):
        colleague = self.profile("colleague", "software_development", "backend_developer", "Python", "intermediate")
        disabled = self.profile("disabled", "ui_ux_design", "ux_designer", "Figma", "beginner")
        disabled.user.is_active = False
        disabled.user.save(update_fields=["is_active"])
        OnboardingProfile.objects.filter(pk=self.designer.pk).update(completed=False)
        self.assertEqual({profile.pk for profile in eligible_profiles()}, {self.backend.pk, colleague.pk})
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database", "AWS_STORAGE_BUCKET_NAME": ""}):
            self.run_collection()
        self.session.client.assert_not_called()
        terms = [query for payload, _ in self.apify.starts for query in payload["queries"].splitlines()]
        self.assertEqual(len(terms), len(set(terms)))
        self.assertEqual(sum("Python Backend Developer intermediate" in query for query in terms), 1)
        self.assertFalse(any("Figma" in query for query in terms))
        new = self.profile("new", "software_development", "backend_developer", "Python", "intermediate")
        starts = len(self.apify.starts)
        result = self.recommendations(new)
        self.assertEqual((result["status"], result["video_count"], result["course_count"]), ("available", 5, 5))
        self.assertFalse(result["can_request_search"])
        self.assertFalse(ProfilePublication.objects.filter(profile=new).exists())
        available = self.client_for(new).post(reverse("learning-search"), {}, format="json")
        self.assertEqual(available.status_code, 200)
        self.assertEqual(available.json()["status"], "available")
        self.assertFalse(CollectionRequest.objects.exists())
        self.assertEqual(len(self.apify.starts), starts)
        self.session.client.assert_not_called()

    def test_same_role_proficiency_and_different_role_isolation(self):
        Knowledge.objects.filter(profile=self.backend, name="Python").update(proficiency="advanced")
        self.apify.video_level = "advanced"
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            self.run_collection(user_id=self.backend.user_id)
        beginner = self.profile("beginner", "software_development", "backend_developer", "Python", "beginner")
        different_role = self.profile("frontend", "software_development", "frontend_developer", "Python", "advanced")
        self.assertEqual(self.recommendations(self.backend)["video_count"], 5)
        novice = self.recommendations(beginner)
        self.assertEqual(novice["video_count"], 0)
        self.assertEqual(novice["course_count"], 5)
        self.assertTrue(novice["can_request_search"])
        self.assertEqual(self.recommendations(different_role)["results"], [])
        OnboardingProfile.objects.filter(pk=self.backend.pk).update(target_job_role="frontend_developer")
        self.assertEqual(self.recommendations(self.backend)["results"], [])

    def test_partial_database_collection_and_resource_metadata(self):
        self.apify.videos = 4
        self.apify.courses = 3
        self.apify.video_metadata = {
            "position": 3, "channel": "Example Channel", "viewCount": 1234,
            "date": "2025-01-02", "duration": 300, "language": "en",
            "thumbnailUrl": "https://i.ytimg.com/example.jpg", "websiteTitle": "YouTube",
            "displayedUrl": "Example display", "emphasizedKeywords": ["Python"],
            "siteLinks": [{"title": "Raw nested value"}], "productInfo": {"example": "raw"},
        }
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            self.run_collection(user_id=self.backend.user_id)
        result = self.recommendations(self.backend)
        self.assertEqual(result["status"], "insufficient_resources")
        self.assertEqual((result["video_count"], result["course_count"]), (4, 3))
        self.assertTrue(result["can_request_search"])
        playlist = self.recommendations(self.backend, "learning-videos", resource_type="playlist")
        self.assertEqual(playlist["count"], 1)
        resource = Resource.objects.get(external_id="py000000000")
        self.assertEqual(resource.first_collected_at, resource.last_collected_at)
        snapshot = resource.latest_snapshot
        self.assertEqual(snapshot.provider_metadata["siteLinks"], [{"title": "Raw nested value"}])
        self.assertEqual(snapshot.provider_metadata["searchQuery"]["type"], "SEARCH")
        self.assertTrue(snapshot.run.raw_results)
        self.assertTrue(RoleResource.objects.filter(resource=resource, job_role="backend_developer").exists())
        self.assertTrue(SkillResource.objects.filter(resource=resource, skill="Python").exists())
        item = next(item for item in result["results"] if item["id"] == str(resource.pk))
        self.assertEqual((item["channel"], item["view_count"], item["search_position"]), ("Example Channel", 1234, 3))
        self.assertEqual((item["published_date"], item["duration"], item["language"]), ("2025-01-02", 300, "en"))
        self.assertEqual(item["thumbnail_url"], "https://i.ytimg.com/example.jpg")
        self.assertNotIn("siteLinks", json.dumps(result))
        with patch("rest_framework.pagination.PageNumberPagination.page_size", 2):
            page = self.recommendations(self.backend, "learning-videos", resource_type="video", platform="youtube")
            self.assertEqual(page["count"], 4)
            self.assertTrue(page["next"])
            self.assertEqual(len(page["results"]), 2)
            self.assertEqual(len(self.recommendations(self.backend, "learning-videos", resource_type="video", page=2)["results"]), 2)

    def test_queue_deduplicates_jobs_and_isolates_status(self):
        colleague = self.profile("colleague", "software_development", "backend_developer", "Python", "intermediate")
        client = self.client_for(self.backend)
        endpoint = reverse("learning-search")
        first = client.post(endpoint, {}, format="json")
        duplicate = client.post(endpoint, {}, format="json")
        other = self.client_for(colleague).post(endpoint, {}, format="json")
        self.assertEqual([first.status_code, duplicate.status_code, other.status_code], [202, 202, 202])
        self.assertEqual(first.json()["request_id"], duplicate.json()["request_id"])
        self.assertNotEqual(first.json()["request_id"], other.json()["request_id"])
        self.assertEqual(CollectionRequest.objects.count(), 1)
        self.assertEqual(SearchSubscription.objects.count(), 2)
        self.assertFalse(self.apify.starts)
        poll = reverse("learning-search-status", args=[first.json()["request_id"]])
        self.assertEqual(client.get(poll).json()["status"], "pending")
        self.assertEqual(self.client_for(colleague).get(poll).status_code, 404)
        self.assertEqual(APIClient().get(poll).status_code, 401)
        self.assertEqual(client.post(endpoint, {"queries": ["arbitrary"]}, format="json").status_code, 400)
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            call_command("process_learning_resource_requests", stdout=StringIO())
        self.assertEqual(client.get(poll).json()["status"], "completed")
        self.assertEqual(self.recommendations(colleague)["status"], "available")
        self.assertEqual(self.recommendations(self.designer)["results"], [])

    def test_rate_limits_and_onboarding_required(self):
        endpoint = reverse("learning-search")
        client = self.client_for(self.backend)
        self.assertEqual(APIClient().post(endpoint, {}, format="json").status_code, 401)
        with patch.dict("os.environ", {"LEARNING_RESOURCE_SEARCH_USER_LIMIT": "1", "LEARNING_RESOURCE_SEARCH_GLOBAL_LIMIT": "1"}):
            self.assertEqual(client.post(endpoint, {}, format="json").status_code, 202)
            self.assertEqual(self.client_for(self.designer).post(endpoint, {}, format="json").status_code, 429)
            CollectionRequest.objects.update(status=CollectionRequest.Status.FAILED)
            self.assertEqual(client.post(endpoint, {}, format="json").status_code, 429)
        OnboardingProfile.objects.filter(pk=self.designer.pk).update(completed=False)
        self.assertEqual(self.client_for(self.designer).post(endpoint, {}, format="json").json()["status"], "onboarding_required")
        self.assertEqual(self.client_for(self.designer).get(reverse("learning-videos")).status_code, 409)

    def test_request_failure_and_insufficient_status(self):
        endpoint = reverse("learning-search")
        client = self.client_for(self.backend)
        first = client.post(endpoint, {}, format="json")
        poll = reverse("learning-search-status", args=[first.json()["request_id"]])
        self.apify.failed = True
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            call_command("process_learning_resource_requests", stdout=StringIO())
        self.assertEqual(client.get(poll).json()["status"], "failed")
        self.apify.failed = False
        self.apify.courses = 0
        retry = client.post(endpoint, {}, format="json")
        retry_poll = reverse("learning-search-status", args=[retry.json()["request_id"]])
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            call_command("process_learning_resource_requests", stdout=StringIO())
        self.assertEqual(client.get(retry_poll).json()["status"], "insufficient_resources")
        self.assertEqual(self.recommendations(self.backend)["video_count"], 5)

    def test_daily_refresh_satisfies_pending_request_without_extra_collection(self):
        client = self.client_for(self.backend)
        queued = client.post(reverse("learning-search"), {}, format="json")
        poll = reverse("learning-search-status", args=[queued.json()["request_id"]])
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            self.run_collection()
            starts = len(self.apify.starts)
            call_command("process_learning_resource_requests", stdout=StringIO())
        self.assertEqual(client.get(poll).json()["status"], "completed")
        self.assertEqual(len(self.apify.starts), starts)

    def test_database_retry_preserves_resource_identity_and_first_seen_timestamp(self):
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            self.run_collection(user_id=self.backend.user_id)
            resource = Resource.objects.get(external_id="py000000000")
            first_collected_at = resource.first_collected_at
            version = resource.latest_snapshot.run_id
            self.run_collection(user_id=self.backend.user_id)
            resource.refresh_from_db()
        self.assertEqual(Resource.objects.filter(external_id="py000000000").count(), 1)
        self.assertEqual(resource.first_collected_at, first_collected_at)
        self.assertGreater(resource.last_collected_at, first_collected_at)
        self.assertNotEqual(resource.latest_snapshot.run_id, version)

    def test_course_only_from_approved_platform_persists_explicit_product_fields(self):
        raw = organic("https://www.coursera.org/learn/python/?utm_source=example", "Python certification course")
        raw.update({
            "price": "49.00", "currency": "USD", "averageRating": "4.8", "duration": "12 hours",
            "instructor": "Example Instructor", "organization": "Example Organization", "certificationAvailable": True,
            "position": 4,
        })
        self.apify.course_fixture = raw
        with patch.dict("os.environ", {"LEARNING_RESOURCE_STORAGE_MODE": "database"}):
            self.run_collection(user_id=self.backend.user_id)
        resource = Resource.objects.get(url="https://www.coursera.org/learn/python")
        snapshot = resource.latest_snapshot
        self.assertEqual(snapshot.pricing, "paid")
        self.assertEqual(snapshot.search_position, 4)
        self.assertEqual(snapshot.original_url, raw["url"])
        self.assertEqual(snapshot.provider_metadata["averageRating"], "4.8")
        result = self.recommendations(self.backend, "learning-courses", resource_type="certification", platform="coursera")
        item = result["results"][0]
        self.assertEqual((item["price"], item["currency"], item["rating"]), ("49.00", "USD", "4.8"))
        self.assertEqual(item["instructor"], "Example Instructor")
        self.assertTrue(item["certification_available"])


class SharedPoolMigrationTests(TransactionTestCase):
    def test_additive_upgrade_preserves_recommendation_and_seeds_pool(self):
        old_target = [("learning_resources", "0001_initial")]
        current_target = [("learning_resources", "0002_shared_resources_and_search")]
        executor = MigrationExecutor(connection)
        executor.migrate(old_target)
        try:
            apps = executor.loader.project_state(old_target).apps
            profile_model = apps.get_model("onboarding", "OnboardingProfile")
            profile = profile_model.objects.create(
                user_id=get_user_model().objects.create_user(username="legacy").pk, completed=True,
                career_domain="software_development", target_job_role="backend_developer", has_previous_projects=False,
            )
            run = apps.get_model("learning_resources", "CollectionRun").objects.create(
                status="published", finished_at=timezone.now(),
            )
            resource = apps.get_model("learning_resources", "Resource").objects.create(
                kind="video", platform="youtube", external_id="legacy00000", url="https://www.youtube.com/watch?v=legacy00000",
            )
            snapshot = apps.get_model("learning_resources", "ResourceSnapshot").objects.create(
                run=run, resource=resource, metadata={
                    "title": "Python tutorial", "description": "Python", "format": "tutorial",
                    "difficulty": "beginner", "pricing": "unknown", "availability": "unknown",
                    "collected_at": run.started_at.isoformat(),
                },
            )
            result = apps.get_model("learning_resources", "ProfileResult").objects.create(
                run=run, profile=profile, profile_updated_at=profile.updated_at, video_count=1,
            )
            apps.get_model("learning_resources", "Recommendation").objects.create(
                result=result, snapshot=snapshot, rank=1, matched_skills=["Python"],
            )
            apps.get_model("learning_resources", "ProfilePublication").objects.create(profile=profile, result=result)
        finally:
            MigrationExecutor(connection).migrate(current_target)
        upgraded = Resource.objects.get(pk=resource.pk)
        self.assertEqual(upgraded.latest_snapshot_id, snapshot.pk)
        self.assertEqual(upgraded.latest_snapshot.title, "Python tutorial")
        self.assertEqual(upgraded.first_collected_at, run.started_at)
        self.assertEqual(ProfilePublication.objects.get(profile_id=profile.pk).result_id, result.pk)
        self.assertTrue(RoleResource.objects.filter(resource=upgraded, job_role="backend_developer").exists())
        self.assertTrue(SkillResource.objects.filter(resource=upgraded, skill="Python").exists())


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
