from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, connections, transaction
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Knowledge, OnboardingProfile, PreviousProject

User = get_user_model()


def onboarding_data(**overrides):
    return {
        "current_status": "student",
        "qualification": "mca",
        "specialization": "Computer Applications",
        "work_experience": "none",
        "career_domain": "software_development",
        "target_job_role": "backend_developer",
        "career_objective": "first_job",
        "preparation_duration": "6_months",
        "programming_languages": [],
        "technical_skills": [],
        "tools_and_technologies": [],
        "has_previous_projects": False,
        **overrides,
    }


def authenticated_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


class OnboardingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(username="student", first_name="Maverick Student", email="student@example.com")
        self.client = authenticated_client(self.user)
        self.profile_url = reverse("onboarding-profile")
        self.options_url = reverse("onboarding-options")

    def post(self, **overrides):
        return self.client.post(self.profile_url, onboarding_data(**overrides), format="json")

    def patch_profile(self, **data):
        return self.client.patch(self.profile_url, data, format="json")

    def test_authentication_required_for_each_operation(self):
        client = APIClient()
        for method, url in (
            (client.get, self.options_url), (client.get, self.profile_url),
            (client.post, self.profile_url), (client.patch, self.profile_url),
        ):
            self.assertEqual(method(url).status_code, 401)

    def test_options_include_all_domains_and_choices(self):
        result = self.client.get(self.options_url).json()["options"]
        self.assertEqual(len(result["career_domains"]), 10)
        self.assertEqual(sum(len(item["roles"]) for item in result["career_domains"]), 32)
        self.assertEqual(len(result["qualification"]), 10)
        self.assertIn({"value": "expert", "label": "Expert"}, result["proficiency"])
        self.assertIn("Django", result["suggestions"]["tools_and_technologies"])

    def test_missing_profile_status_then_creation_and_retrieval(self):
        self.assertEqual(
            self.client.get(self.profile_url).json(),
            {"success": True, "completed": False, "profile": None},
        )
        self.assertEqual(self.patch_profile(college="College").status_code, 404)
        created = self.post()
        self.assertEqual(created.status_code, 201, created.json())
        self.assertTrue(created.json()["completed"])
        profile = created.json()["profile"]
        self.assertEqual(profile["full_name"], self.user.first_name)
        self.assertEqual(profile["email"], self.user.email)
        for field in ("programming_languages", "technical_skills", "tools_and_technologies", "projects", "certifications"):
            self.assertEqual(profile[field], [])
        self.assertIn("no-store", created["Cache-Control"])
        self.assertEqual(self.client.get(self.profile_url).json(), created.json())
        self.user.first_name = "Updated Account Name"
        self.user.save(update_fields=["first_name"])
        self.assertEqual(self.client.get(self.profile_url).json()["profile"]["full_name"], "Updated Account Name")

    def test_duplicate_post_and_database_uniqueness(self):
        self.assertEqual(self.post().status_code, 201)
        duplicate = self.post(specialization="Different")
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("profile", duplicate.json()["errors"])
        profile = OnboardingProfile.objects.get(user=self.user)
        self.assertEqual(profile.specialization, "Computer Applications")
        fields = {name: value for name, value in onboarding_data().items() if name not in Knowledge.Category.values}
        with self.assertRaises(IntegrityError), transaction.atomic():
            OnboardingProfile.objects.create(user=self.user, **fields)

    def test_required_fields_must_be_sent(self):
        for field in onboarding_data():
            with self.subTest(field=field):
                payload = onboarding_data()
                del payload[field]
                response = self.client.post(self.profile_url, payload, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json()["errors"])
        self.assertFalse(OnboardingProfile.objects.exists())

    def test_rejects_invalid_choices_types_and_ownership_fields(self):
        invalid = {
            "current_status": "unknown",
            "qualification": "unknown",
            "career_domain": "finance",
            "target_job_role": "data_analyst",
            "preparation_duration": "2_months",
            "specialization": 42,
            "has_previous_projects": "false",
            "tools_and_technologies": {"name": "Git"},
            "certifications": [42],
            "college": "Invalid\x00name",
            "programming_languages": [{"name": "Python", "proficiency": "novice"}],
            "technical_skills": [{"name": "SQL", "proficiency": "beginner", "score": 100}],
            "user": 2,
            "user_id": 2,
            "email": "other@example.com",
            "full_name": "Other",
            "completed": True,
        }
        for field, value in invalid.items():
            with self.subTest(field=field):
                response = self.post(**{field: value})
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json()["errors"])
        self.assertFalse(OnboardingProfile.objects.exists())

    def test_normalizes_custom_entries_and_rejects_duplicates_and_blank_names(self):
        python = {"name": "Python", "proficiency": "beginner"}
        duplicates = {
            "programming_languages": [python, {**python, "name": " PYTHON "}],
            "technical_skills": [
                {"name": "REST APIs", "proficiency": "expert"},
                {"name": " rest   APIs ", "proficiency": "beginner"},
            ],
            "tools_and_technologies": ["VS Code", " vs   CODE "],
            "certifications": ["Python Course", " python   course "],
        }
        for field, entries in duplicates.items():
            self.assertIn(field, self.post(**{field: entries}).json()["errors"])
        for value in ("  ", "\t"):
            self.assertIn("certifications", self.post(certifications=[value]).json()["errors"])
        self.assertEqual(self.post(tools_and_technologies=["No Experience"]).status_code, 400)
        self.assertEqual(self.post(technical_skills=[{**python, "name": "None"}]).status_code, 400)
        self.assertEqual(self.post(tools_and_technologies=["A" * 81]).status_code, 400)
        self.assertEqual(self.post(certifications=[f"Course {n}" for n in range(51)]).status_code, 400)
        response = self.post(
            programming_languages=[python, {"name": " Elm ", "proficiency": "intermediate"}],
            technical_skills=[
                {"name": " REST   APIs ", "proficiency": "advanced"}, {"name": "SQL", "proficiency": "expert"},
            ],
            tools_and_technologies=["Git", " VS   Code "],
            certifications=[" Python   Course ", "Advanced SQL"],
        )
        self.assertEqual(response.status_code, 201)
        profile = response.json()["profile"]
        self.assertEqual(profile["tools_and_technologies"], ["Git", "VS Code"])
        self.assertEqual(profile["certifications"], ["Python Course", "Advanced SQL"])
        self.assertEqual(profile["technical_skills"][0]["name"], "REST APIs")
        self.assertEqual(profile["programming_languages"][1]["name"], "Elm")
        self.assertEqual(Knowledge.objects.count(), 4)

    def test_project_validation_and_atomic_replacement_on_patch(self):
        demo = {"title": "Demo", "description": "First project", "technologies_used": [" Git "]}
        api = {"title": "API", "description": "Second project"}
        self.assertEqual(self.post(has_previous_projects=True).status_code, 400)
        self.assertEqual(self.post(has_previous_projects=True, projects=[]).status_code, 400)
        self.assertEqual(self.post(projects=[demo]).status_code, 400)
        self.assertEqual(self.post(has_previous_projects=True, projects=[demo, demo]).status_code, 400)
        created = self.post(has_previous_projects=True, projects=[demo, api], certifications=["Course"])
        self.assertEqual(created.status_code, 201)
        self.assertEqual(PreviousProject.objects.count(), 2)
        projects = created.json()["profile"]["projects"]
        self.assertEqual(projects[0]["technologies_used"], ["Git"])
        self.assertEqual(projects[1]["technologies_used"], [])
        self.assertEqual(self.patch_profile(has_previous_projects=False).status_code, 400)
        self.assertEqual(self.patch_profile(projects=[]).status_code, 400)
        self.assertEqual(self.patch_profile(projects=[{"title": "Incomplete"}]).status_code, 400)
        result = self.patch_profile(projects=[api]).json()["profile"]
        self.assertEqual(result["projects"], [{**api, "technologies_used": []}])
        self.assertEqual(result["certifications"], ["Course"])
        result = self.patch_profile(has_previous_projects=False, projects=[], certifications=[]).json()["profile"]
        self.assertEqual(result["projects"], [])
        self.assertEqual(result["certifications"], [])
        self.assertTrue(result["completed"])

    def test_patch_validates_combined_career_and_replaces_only_submitted_collections(self):
        skill = {"name": "SQL", "proficiency": "expert"}
        self.assertEqual(self.post(programming_languages=[{"name": "Python", "proficiency": "beginner"}],
                                   technical_skills=[skill]).status_code, 201)
        self.assertEqual(self.patch_profile(career_domain="data_science_and_analytics").status_code, 400)
        self.assertEqual(self.patch_profile(technical_skills=[{"name": "SQL"}]).status_code, 400)
        response = self.patch_profile(career_domain="data_science_and_analytics", target_job_role="data_analyst",
                              programming_languages=[])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["profile"]["programming_languages"], [])
        self.assertEqual(response.json()["profile"]["technical_skills"], [skill])

    def test_other_users_cannot_read_or_update_profile(self):
        self.assertEqual(self.post().status_code, 201)
        other = User.objects.create_user(username="other", email="other@example.com")
        client = authenticated_client(other)
        self.assertIsNone(client.get(self.profile_url, {"user_id": self.user.pk}).json()["profile"])
        self.assertEqual(client.patch(self.profile_url, {"college": "Other"}, format="json").status_code, 404)
        self.assertEqual(client.post(self.profile_url, onboarding_data(user_id=self.user.pk), format="json").status_code, 400)
        self.assertEqual(self.client.get(self.profile_url).json()["profile"]["college"], "")

    @patch("apps.onboarding.serializers.PreviousProject.objects.bulk_create", side_effect=IntegrityError)
    def test_related_failure_rolls_back_profile_and_child_changes(self, _):
        project = {"title": "Demo", "description": "Example"}
        language = {"name": "Python", "proficiency": "beginner"}
        with self.assertRaises(IntegrityError):
            self.post(programming_languages=[language], has_previous_projects=True, projects=[project])
        self.assertFalse(OnboardingProfile.objects.exists())
        self.assertFalse(Knowledge.objects.exists())
        self.assertEqual(self.post(programming_languages=[language]).status_code, 201)
        with self.assertRaises(IntegrityError):
            self.patch_profile(programming_languages=[], has_previous_projects=True, projects=[project])
        profile = self.client.get(self.profile_url).json()["profile"]
        self.assertEqual(profile["programming_languages"], [language])
        self.assertFalse(profile["has_previous_projects"])


class ConcurrentOnboardingTests(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_no_key_update")
    def test_concurrent_creation_keeps_one_complete_profile(self):
        user = User.objects.create_user(username="student")
        url = reverse("onboarding-profile")
        clients = [authenticated_client(user), authenticated_client(user)]
        barrier = Barrier(2, timeout=5)

        def submit(client):
            try:
                barrier.wait()
                return client.post(url, onboarding_data(), format="json").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(submit, clients)), [201, 400])
        self.assertTrue(OnboardingProfile.objects.get(user=user).completed)
