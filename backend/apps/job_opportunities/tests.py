from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.learning_resources.collection import start_run as start_learning_run
from apps.learning_resources.provider import CollectionError
from apps.learning_resources.models import CollectionRun
from apps.onboarding.models import Knowledge, OnboardingProfile

from .collection import execute, start_run
from .models import Job, JobRecommendation, JobRequest, JobRole, JobRun, JobSkill, JobSnapshot
from .normalization import normalized
from .planning import eligible_profiles, grouped_searches
from .provider import Settings
from .requests import process_next


def record(**changes):
    return {
        "title": "Junior Backend Developer", "company": "Example",
        "source_url": "https://example.com/jobs/123?utm_source=board", "external_id": "job-123",
        "description": "<b>Backend work</b> recruiter@example.com", "location": "Bhubaneswar, India",
        "city": "Bhubaneswar", "country": "India", "employment_type": "full_time",
        "experience_level": "entry_level", "experience_min": 0, "experience_max": 2,
        "application_links": [{"url": "https://example.com/jobs/123?utm_source=mail", "source": "Employer"}],
        "required_skills": ["Python", "Django"], "provider_metadata": {"benefits": ["Training"]},
        **changes,
    }


class FixtureProvider:
    identifier = "internal-fixture"

    def __init__(self, entries=None):
        self.calls = []
        self.entries = [record()] if entries is None else entries

    def collect(self, searches, settings, *, deadline):
        self.calls.append((searches, settings.max_charge))
        return {search: self.entries for search in searches}


class JobTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict("os.environ", {
            "JOB_MIN_FRESH_RESULTS": "1", "JOB_MAX_RESULTS_PER_ROLE": "30",
            "JOB_FRESHNESS_HOURS": "24", "JOB_SEARCH_USER_LIMIT": "3", "JOB_SEARCH_GLOBAL_LIMIT": "20",
            "JOB_MAX_QUERIES": "100", "JOB_MAX_CHARGE_USD": "0.25", "APIFY_JOBS_ACTOR_ID": "",
        }))
        self.settings = Settings.load()
        self.profile = self.make_profile("student")

    def make_profile(self, username, role="backend_developer", completed=True, active=True, experience="none"):
        user = get_user_model().objects.create_user(
            username=username, email=f"{username}@sensitive.example", is_active=active,
        )
        profile = OnboardingProfile.objects.create(
            user=user, career_domain="software_development", target_job_role=role,
            qualification="btech", work_experience=experience, career_objective="first_job",
            completed=completed, has_previous_projects=False,
        )
        for skill in ("Python", "Private user private@sensitive.example"):
            Knowledge.objects.create(
                profile=profile, name=skill, category=Knowledge.Category.SKILL,
                normalized_name=skill.casefold(), proficiency="intermediate",
            )
        return profile

    def client_for(self, profile):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(profile.user).access_token}")
        return client

    def collect(self, provider=None):
        return execute(eligible_profiles(), self.settings, provider or FixtureProvider())

    def test_eligibility_role_grouping_and_dry_run(self):
        peer = self.make_profile("peer")
        frontend = self.make_profile("frontend", "frontend_developer")
        self.make_profile("inactive", active=False)
        self.make_profile("incomplete", "software_engineer", completed=False)
        profiles = eligible_profiles()
        self.assertEqual({row.pk for row in profiles}, {self.profile.pk, peer.pk, frontend.pk})
        bases, extras = grouped_searches(profiles, 100)
        self.assertEqual({query.role for query in bases}, {"frontend_developer", "backend_developer"})
        self.assertTrue(any("Python" in query.term for query in extras))
        self.assertTrue(any("entry level" in query.term for query in extras))
        self.assertFalse(any("@" in query.term or "Private" in query.term for query in bases + extras))
        with patch("apps.job_opportunities.management.commands.refresh_job_opportunities.configured_provider") as provider:
            output = StringIO()
            call_command("refresh_job_opportunities", dry_run=True, job_role="backend_developer", stdout=output)
            self.assertIn("2 eligible profiles, 1 base queries", output.getvalue())
            call_command("refresh_job_opportunities", user_id=9999, stdout=output)
            self.assertIn("No eligible", output.getvalue())
            provider.assert_not_called()
        self.assertFalse(JobRun.objects.exists())
        with self.assertRaisesMessage(CommandError, "selecting a Google Jobs Actor"):
            call_command("refresh_job_opportunities", check_config=True)

    def test_normalization_nulls_rejects_unsafe_links_and_invalid_ranges(self):
        fields, details, metadata = normalized(record(
            salary_min=900, salary_max=100, currency="INR",
            application_links=[
                {"url": "javascript:unsafe"}, {"url": "https://127.0.0.1/apply"},
                {"url": "https://user@example.com/123"}, {"url": "https://example.com/apply/123"},
            ],
            provider_metadata={"benefits": ["Training", "person@example.com"], "private_contact": "hide"},
        ))
        self.assertIsNone(fields["salary_min"])
        self.assertIsNone(fields["posted_at"])
        self.assertEqual(len(details["application_links"]), 1)
        self.assertEqual(details["canonical_url"], "https://example.com/jobs/123")
        self.assertNotIn("<b>", details["description"])
        self.assertNotIn("@", details["description"])
        self.assertNotIn("private_contact", metadata)
        self.assertNotIn("@", str(metadata))
        self.assertIsNone(normalized(record(company=None)))

    def test_persistence_reuse_recommendation_and_role_isolation(self):
        provider = FixtureProvider([record(), record(
            external_id="board-id", source_url="https://jobs.example.com/vacancy/456",
            application_links=[
                {"url": "https://example.com/jobs/123", "source": "Employer"},
                {"url": "https://jobs.example.com/vacancy/456", "source": "Board"},
            ],
        )])
        run = self.collect(provider)
        self.assertEqual(run.job_count, 1)
        self.assertEqual(run.status, "completed")
        self.assertEqual(JobSnapshot.objects.count(), 1)
        job = Job.objects.get()
        self.assertEqual(len(job.latest_snapshot.details["application_links"]), 2)
        self.assertTrue(JobRole.objects.filter(job=job, job_role="backend_developer").exists())
        self.assertTrue(JobSkill.objects.filter(job=job, skill="django", requirement="required").exists())
        self.assertEqual(JobRecommendation.objects.get().rank, 1)
        self.collect(provider)
        self.assertEqual(Job.objects.get().pk, job.pk)
        self.assertEqual(JobSnapshot.objects.count(), 2)
        new = self.make_profile("new")
        other = self.make_profile("other", "frontend_developer")
        starts = len(provider.calls)
        response = self.client_for(new).get(reverse("job-recommendations")).json()
        self.assertEqual(response["status"], "available")
        item = response["results"][0]
        self.assertEqual(item["matched_skills"], ["Python"])
        self.assertEqual(item["skills_not_listed_in_profile"], ["Django"])
        self.assertEqual(item["experience_compatibility"], "overlaps_reported_range")
        self.assertNotIn("provider_metadata", item)
        self.assertEqual(len(provider.calls), starts)
        self.assertFalse(JobRecommendation.objects.filter(profile=new).exists())
        self.assertEqual(self.client_for(other).get(reverse("job-list")).json()["count"], 0)
        self.assertEqual(self.client_for(other).get(reverse("job-detail", args=[job.pk])).status_code, 404)
        self.assertFalse(CollectionRun.objects.exists())

    def test_freshness_filter_expiry_posting_and_pagination(self):
        fixtures = [
            record(external_id=f"vacancy-{n}", source_url=f"https://example.com/jobs/{n}", application_links=[],
                   work_mode="remote", salary_min=50000, salary_max=70000, currency="INR",
                   salary_period="month", posted_at="2026-12-01T00:00:00Z")
            for n in range(1, 4)
        ]
        self.collect(FixtureProvider(fixtures))
        jobs = list(Job.objects.order_by("pk"))
        Job.objects.filter(pk=jobs[0].pk).update(last_collected_at=timezone.now() - timedelta(days=2))
        Job.objects.filter(pk=jobs[1].pk).update(availability="expired")
        client = self.client_for(self.profile)
        self.assertEqual(client.get(reverse("job-detail", args=[jobs[1].pk])).status_code, 404)
        stale = client.get(reverse("job-list"), {"freshness": "stale"}).json()
        self.assertEqual(stale["count"], 1)
        self.assertEqual(stale["results"][0]["freshness"], "stale")
        filters = {"skill": "Django", "work_mode": "remote", "posted_since": "2026-12-01",
                   "salary_min": 60000, "currency": "INR", "salary_period": "month"}
        with patch("rest_framework.pagination.PageNumberPagination.page_size", 1):
            result = client.get(reverse("job-recommendations"), filters).json()
            self.assertEqual(result["count"], 2)
            self.assertTrue(result["next"])
            self.assertEqual(result["results"][0]["freshness"], "fresh")
            self.assertEqual(result["fresh_job_count"], 1)
        self.assertEqual(client.get(reverse("job-list"), {"salary_min": 60000}).status_code, 400)

    def test_queue_limits_ownership_and_completion(self):
        new = self.make_profile("new")
        other = self.make_profile("other", "frontend_developer")
        client = self.client_for(self.profile)
        search = reverse("job-search")
        with patch.dict("os.environ", {"JOB_SEARCH_USER_LIMIT": "1", "JOB_SEARCH_GLOBAL_LIMIT": "1"}):
            first = client.post(search, {}, format="json")
            second = client.post(search, {}, format="json")
            peer = self.client_for(new).post(search, {}, format="json")
            self.assertEqual(first.status_code, 202)
            self.assertEqual(first.json()["request_id"], second.json()["request_id"])
            self.assertNotEqual(peer.json()["request_id"], first.json()["request_id"])
            self.assertEqual(self.client_for(other).post(search, {}, format="json").status_code, 429)
            self.assertEqual(JobRequest.objects.count(), 1)
            self.assertFalse(JobRun.objects.exists())
            poll = reverse("job-search-status", args=[first.json()["request_id"]])
            self.assertEqual(self.client_for(new).get(poll).status_code, 404)
            self.assertEqual(client.get(poll).json()["status"], "pending")
            provider = FixtureProvider()
            with patch("apps.job_opportunities.management.commands.process_job_collection_requests.configured_provider",
                       return_value=provider):
                call_command("process_job_collection_requests", stdout=StringIO())
            self.assertEqual(client.get(poll).json()["status"], "completed")
            self.assertEqual(client.post(search, {}, format="json").status_code, 200)
            Job.objects.update(last_collected_at=timezone.now() - timedelta(days=2))
            self.assertEqual(client.post(search, {}, format="json").status_code, 429)
        self.assertEqual(client.post(search, {"actor": "anything"}, format="json").status_code, 400)
        self.assertEqual(APIClient().get(reverse("job-list")).status_code, 401)
        incomplete = self.make_profile("incomplete", completed=False)
        self.assertEqual(self.client_for(incomplete).get(reverse("job-list")).status_code, 409)

    def test_provider_failure_rollback_and_overlap_preserve_publication(self):
        first = self.collect()
        original = Job.objects.get().latest_snapshot_id
        with patch.object(FixtureProvider, "collect", side_effect=CollectionError("quota", "Job provider quota reached.")):
            with self.assertRaises(CollectionError):
                self.collect()
        with patch("apps.job_opportunities.collection.JobRecommendation.objects.bulk_create", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                self.collect()
        self.assertEqual(Job.objects.get().latest_snapshot_id, original)
        self.assertEqual(JobRecommendation.objects.get().run_id, first.pk)
        self.assertEqual(JobRun.objects.filter(status="failed").count(), 2)
        start_run("fixture")
        provider = FixtureProvider()
        with self.assertRaisesMessage(CollectionError, "already running"):
            self.collect(provider)
        self.assertFalse(provider.calls)

    def test_empty_worker_and_experience_mismatch(self):
        client = self.client_for(self.profile)
        queued = client.post(reverse("job-search"), {}, format="json")
        poll = reverse("job-search-status", args=[queued.json()["request_id"]])
        provider = FixtureProvider([record(experience_min=5, experience_max=None)])
        job = process_next(self.settings, provider)
        self.assertEqual(job.status, "insufficient_results")
        self.assertEqual(client.get(poll).json()["status"], "insufficient_results")
        data = client.get(reverse("job-recommendations")).json()
        self.assertEqual(data["fresh_job_count"], 0)
        self.assertEqual(data["results"][0]["experience_compatibility"], "outside_reported_range")
        self.assertGreaterEqual(len(provider.calls), 2)
        self.assertLessEqual(sum(charge for _, charge in provider.calls), self.settings.max_charge)

    def test_absent_and_malformed_results_preserve_previous_jobs(self):
        self.collect()
        original = Job.objects.get().latest_snapshot_id
        self.assertEqual(self.collect(FixtureProvider([])).status, "insufficient_results")
        with self.assertRaisesMessage(CollectionError, "Unexpected job record format"):
            self.collect(FixtureProvider([{"unexpected": "schema"}]))
        self.assertEqual(Job.objects.get().latest_snapshot_id, original)



    def test_onboarding_change_prevents_publication(self):
        provider = FixtureProvider()
        collect = provider.collect

        def change_onboarding(*args, **kwargs):
            OnboardingProfile.objects.filter(pk=self.profile.pk).update(updated_at=timezone.now() + timedelta(seconds=1))
            return collect(*args, **kwargs)

        provider.collect = change_onboarding
        with self.assertRaisesMessage(CollectionError, "profile changed"):
            self.collect(provider)
        self.assertFalse(Job.objects.exists())
        self.assertEqual(JobRun.objects.get().failure_code, "profile_changed")

    def test_learning_and_job_collection_leases_are_independent(self):
        first = start_learning_run(isolated=False)
        run = self.collect()
        self.assertEqual(run.status, "completed")
        first.refresh_from_db()
        self.assertEqual(first.status, CollectionRun.Status.COLLECTING)
        start_run("other-fixture")
        self.assertEqual(CollectionRun.objects.count(), 1)
