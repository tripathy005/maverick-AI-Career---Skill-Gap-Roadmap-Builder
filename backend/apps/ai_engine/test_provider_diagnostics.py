import io
import json
import logging
import os
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.assessments.models import Assessment, GenerationLease
from apps.learning_resources.models import TopicPlan
from apps.learning_resources.topics import ensure_topic_plans
from apps.onboarding.models import OnboardingProfile
from apps.roadmaps import services as roadmap_services
from apps.roadmaps.models import CareerRoadmapTemplate, CheckpointProgress, RoadmapEnrollment
from config.settings.base import SafeConsoleFormatter

from .openrouter import MAX_ERROR_BYTES, OpenRouterClient, OpenRouterConfig, OpenRouterError
from .providers import get_ai_client

FIXTURE_KEY = "fixture-backend-key-never-log"
PRIVATE_MARKER = "student-private-prompt@example.invalid"
REQUEST_ID = "a" * 32
ASSESSMENT_METADATA = {
    "target_role": "Backend Developer",
    "difficulty_level": 1,
    "difficulty_label": "Beginner",
    "question_count": 10,
    "assessment_type": "career_growth",
}
PROVIDER_ENV = {
    "AI_PRIMARY_PROVIDER": "deepseek",
    "AI_FALLBACK_PROVIDER": "openrouter",
    "DEEPSEEK_API_KEY": FIXTURE_KEY,
    "DEEPSEEK_BASE_URL": "https://api.deepseek.com",
    "DEEPSEEK_MODEL": "deepseek-flash",
    "DEEPSEEK_TIMEOUT_SECONDS": "60",
    "DEEPSEEK_MAX_OUTPUT_TOKENS": "8192",
    "OPENROUTER_API_KEY": "fixture-openrouter-key-never-log",
    "OPENROUTER_BASE_URL": "https://openrouter.ai/api/v1",
    "OPENROUTER_MODEL": "openrouter/free",
    "OPENROUTER_MAX_RETRIES": "2",
}


def body(content):
    return io.BytesIO(json.dumps(content).encode())


def response(content):
    result = body(content)
    result.status = 200
    return result


def accepted():
    return completion('{"ok": true}')


def completion(content):
    return response({"choices": [{"finish_reason": "stop", "message": {"content": content}}]})


def rejected(status, details=None, *, stream=None, phrase="Upstream error"):
    if stream is None:
        stream = body({"error": details})
    return HTTPError("https://api.deepseek.com/chat/completions", status, phrase, {}, stream)


def render_logs(records):
    return [SafeConsoleFormatter().format(record) for record in records]


def assert_deepseek_payload(test, request, schema_fields):
    test.assertEqual(request.full_url, "https://api.deepseek.com/chat/completions")
    payload = json.loads(request.data)
    test.assertNotIn("response_format", payload)
    test.assertEqual(payload["model"], "deepseek-flash")
    test.assertEqual(payload["thinking"], {"type": "disabled"})
    test.assertEqual(payload["safety_check"], {"level": "high"})
    test.assertEqual(payload["max_tokens"], 8192)
    instruction = payload["messages"][0]
    test.assertEqual(instruction["role"], "system")
    prefix, schema = instruction["content"].split("\n", 1)
    test.assertEqual(prefix, "Return JSON matching this schema:")
    test.assertCountEqual(json.loads(schema).get("required", []), schema_fields)


class ProviderDiagnosticsTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, PROVIDER_ENV))
        self.opener = Mock()
        self.enterContext(patch("apps.ai_engine.openrouter.build_opener", return_value=self.opener))

    def generate(self):
        return get_ai_client().generate(
            lambda: [{"role": "user", "content": PRIVATE_MARKER}],
            lambda value: value,
            json_schema={"type": "object"}, deadline=monotonic() + 90, attempts=3,
            operation="assessment", request_id=REQUEST_ID,
        )

    def terminal_error(self, upstream, status, reason, code):
        self.opener.reset_mock()
        if isinstance(upstream, HTTPError):
            self.opener.open.side_effect = upstream
        else:
            self.opener.open.side_effect = [upstream]
        with self.assertLogs("maverick.ai") as logs, self.assertRaises(OpenRouterError) as caught:
            self.generate()
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(self.opener.open.call_count, 1)
        line = next(line for line in render_logs(logs.records) if "event=attempt_failed" in line)
        self.assertIn(f"request_id={REQUEST_ID}", line)
        self.assertIn(f"provider_status={status}", line)
        self.assertIn(f"provider_reason={reason}", line)
        clean_logs = "\n".join(render_logs(logs.records))
        for marker in (FIXTURE_KEY, PRIVATE_MARKER, "Authorization", "upstream-private-payload"):
            self.assertNotIn(marker, clean_logs)
            self.assertNotIn(marker, str(caught.exception))

    def test_permanent_rejections_have_distinct_safe_reasons(self):
        cases = (
            (400, {"code": "invalid_parameters"}, "invalid_parameters", "provider_rejected"),
            (422, {"message": PRIVATE_MARKER}, "invalid_parameters", "provider_rejected"),
            (400, {"type": "invalid_request_error", "message": "Model Not Exist"}, "unsupported_model", "provider_rejected"),
            (404, {"code": "model_not_found"}, "unsupported_model", "provider_rejected"),
            (404, {"code": "not_found"}, "request_rejected", "provider_rejected"),
            (401, {"code": "invalid_api_key"}, "authentication_failed", "provider_auth"),
            (402, {"message": PRIVATE_MARKER}, "insufficient_balance", "provider_quota"),
            (403, {"code": "permission_denied"}, "access_denied", "provider_auth"),
            (400, {"code": PRIVATE_MARKER, "metadata": {"raw": "upstream-private-payload"}}, "request_rejected", "provider_rejected"),
        )
        for status, details, reason, code in cases:
            with self.subTest(status=status, reason=reason):
                self.terminal_error(rejected(status, details), status, reason, code)

    def test_content_rejections_never_retry_or_fall_back(self):
        cases = (
            (400, rejected(400, {"message": "Content Exists Risk"}), "provider_rejected"),
            (400, rejected(400, stream=io.BytesIO(b"Content Exists Risk")), "provider_rejected"),
            (400, rejected(400, stream=io.BytesIO(), phrase="Content Exists Risk"), "provider_rejected"),
            (503, rejected(503, {"metadata": {"error_type": "content_policy_violation"}}), "provider_unavailable"),
            (200, response({"choices": [{"finish_reason": "content_filter", "message": {"content": PRIVATE_MARKER}}]}), "content_filtered"),
            (200, response({"choices": [{"finish_reason": "error", "error": {
                "code": 403, "metadata": {"error_type": "refusal", "raw": PRIVATE_MARKER},
            }}]}), "content_filtered"),
        )
        for status, upstream, code in cases:
            with self.subTest(status=status, code=code):
                self.terminal_error(upstream, status, "content_filtered", code)

    def test_unusable_error_bodies_do_not_hide_the_status(self):
        oversized = io.BytesIO(b"x" * (MAX_ERROR_BYTES * 2))
        with patch.object(oversized, "read1", wraps=oversized.read1) as read:
            self.terminal_error(rejected(400, stream=oversized), 400, "request_rejected", "provider_rejected")
        read.assert_called_once_with(MAX_ERROR_BYTES + 1)
        self.assertTrue(oversized.closed)
        stream = io.BytesIO()
        with patch.object(stream, "read1", side_effect=TimeoutError):
            self.terminal_error(rejected(422, stream=stream), 422, "invalid_parameters", "provider_rejected")
        self.assertTrue(stream.closed)
        html = io.BytesIO(b"<html>upstream-private-payload</html>")
        self.terminal_error(rejected(400, stream=html), 400, "request_rejected", "provider_rejected")

    def test_rate_limit_and_temporary_error_still_use_fallback(self):
        for status, reason in ((429, "rate_limited"), (503, "temporary_failure")):
            with self.subTest(status=status):
                self.opener.reset_mock()
                self.opener.open.side_effect = [rejected(status), accepted()]
                with self.assertLogs("maverick.ai") as logs:
                    result, _ = self.generate()
                self.assertEqual(result, {"ok": True})
                self.assertEqual(
                    [call.args[0].host for call in self.opener.open.call_args_list],
                    ["api.deepseek.com", "openrouter.ai"],
                )
                primary, fallback_request = [call.args[0] for call in self.opener.open.call_args_list]
                assert_deepseek_payload(self, primary, [])
                self.assertEqual(json.loads(fallback_request.data)["response_format"], {
                    "type": "json_schema",
                    "json_schema": {"name": "assessment", "strict": True, "schema": {"type": "object"}},
                })
                lines = render_logs(logs.records)
                source = next(line for line in lines if "event=attempt_failed" in line)
                fallback = next(line for line in lines if "event=fallback" in line)
                self.assertIn(f"request_id={REQUEST_ID}", source)
                self.assertIn(f"provider_status={status}", source)
                self.assertIn(f"provider_reason={reason}", source)
                self.assertNotIn("provider_status=", fallback)

    def test_openrouter_transport_retry_distinguishes_wire_and_embedded_status(self):
        self.opener.open.side_effect = [
            response({"error": {"code": 503, "message": "upstream-private-payload"}}), accepted(),
        ]
        sleeper = Mock()
        client = OpenRouterClient(OpenRouterConfig.from_environment(), opener=self.opener, sleeper=sleeper)
        with patch.dict(os.environ, {"AI_PRIMARY_PROVIDER": "openrouter"}), patch.object(
            OpenRouterClient, "from_environment", return_value=client,
        ), self.assertLogs("maverick.ai") as logs:
            result, _ = self.generate()
        self.assertEqual(result, {"ok": True})
        sleeper.assert_called_once_with(1)
        retry = next(line for line in render_logs(logs.records) if "event=transport_retry" in line)
        self.assertIn(f"request_id={REQUEST_ID}", retry)
        self.assertIn("provider_status=200", retry)
        self.assertIn("provider_error_status=503", retry)
        self.assertIn("provider_reason=temporary_failure", retry)
        self.assertNotIn("upstream-private-payload", retry)

    def test_read_timeout_preserves_status_if_headers_arrived(self):
        upstream = response({})
        self.opener.open.side_effect = [upstream, accepted()]
        with patch.object(upstream, "read1", side_effect=TimeoutError), self.assertLogs("maverick.ai") as logs:
            result, _ = self.generate()
        self.assertEqual(result, {"ok": True})
        attempt = next(line for line in render_logs(logs.records) if "event=attempt_failed" in line)
        self.assertIn(f"request_id={REQUEST_ID}", attempt)
        self.assertIn("provider_status=200", attempt)
        self.assertIn("provider_reason=temporary_failure", attempt)
        self.assertIn("ai_error=timeout", attempt)

    def test_formatter_rejects_untrusted_diagnostic_fields(self):
        record = logging.LogRecord("maverick.ai", logging.WARNING, "", 0, PRIVATE_MARKER, (), None)
        record.ai_http_status = PRIVATE_MARKER
        record.ai_reported_status = True
        record.ai_rejection_reason = PRIVATE_MARKER
        line = SafeConsoleFormatter().format(record)
        self.assertNotIn(PRIVATE_MARKER, line)
        self.assertNotIn("provider_status=", line)
        self.assertNotIn("provider_error_status=", line)
        self.assertNotIn("provider_reason=", line)


class AssessmentProviderDiagnosticsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.student = get_user_model().objects.create_user(username=PRIVATE_MARKER, email=PRIVATE_MARKER)
        role = "backend_developer"
        OnboardingProfile.objects.create(
            user=self.student, current_status="student", qualification="btech", specialization="Software engineering",
            work_experience="none", career_domain="software_development", target_job_role=role,
            career_objective="first_job", preparation_duration="6_months", completed=True, has_previous_projects=False,
        )
        now = timezone.now()
        template = CareerRoadmapTemplate.objects.create(
            role_key=role, display_role="Backend Developer", description="Synthetic roadmap", version=1,
            total_duration_days=7, ai_model="fixture", prompt_version="fixture", published_at=now,
        )
        checkpoint = template.checkpoints.create(
            order=1, title="Python functions", description="Synthetic checkpoint", duration_days=7,
            topics=["Python functions"], related_skill_keys=["python"], learning_objectives=["Explain return values"],
            assessment_scope="Python functions",
        )
        enrollment = RoadmapEnrollment.objects.create(
            student=self.student, role_key=role, template=template, started_at=now,
        )
        CheckpointProgress.objects.create(
            enrollment=enrollment, checkpoint=checkpoint, status=CheckpointProgress.Status.ACTIVE, started_at=now,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)
        self.opener = Mock()
        self.enterContext(patch.dict(os.environ, PROVIDER_ENV))
        self.enterContext(patch("apps.ai_engine.openrouter.build_opener", return_value=self.opener))

    def test_rejection_keeps_public_response_and_correlates_private_diagnostics(self):
        self.opener.open.side_effect = rejected(422, {"message": "upstream-private-payload " + PRIVATE_MARKER})
        with self.assertLogs("maverick.ai") as logs:
            result = self.client.post(reverse("assessment-generate"), {}, format="json")
        self.assertEqual(result.status_code, 503)
        self.assertEqual(result.json(), {
            "success": False, "error_code": "AI_UNAVAILABLE", "generation_failed": True,
            "message": "Assessment generation is temporarily unavailable. No daily attempt was used.",
        })
        line = next(line for line in render_logs(logs.records) if "event=attempt_failed" in line)
        self.assertIn(f"request_id={result['X-Request-ID']}", line)
        self.assertIn("provider_status=422", line)
        self.assertIn("provider_reason=invalid_parameters", line)
        self.assertNotIn(PRIVATE_MARKER, line)
        self.assertNotIn("upstream-private-payload", line)
        self.assertEqual(self.opener.open.call_count, 1)
        self.assertFalse(Assessment.objects.filter(student=self.student).exists())
        self.assertFalse(GenerationLease.objects.filter(student=self.student).exists())

    def test_valid_deepseek_assessment_is_published(self):
        prompts = (
            ("Which keyword starts a function definition?", "def", "class", "return", "import"),
            ("What value comes back when a function ends without returning anything?", "None", "True", "0", "[]"),
            ("How do callers supply a named argument?", "name=value", "name:value", "name==value", "name->value"),
            ("What does an argument default provide?", "A value for an omitted argument", "A type hint", "A shortcut name", "A global"),
            ("Where is a variable assigned inside a function normally visible?", "Inside the function", "In every module", "In classes only", "In the caller"),
            ("Which syntax calls a function named greet?", "greet()", "greet[]", "greet{}", "greet<>"),
            ("Which statement exits the function with a result?", "return", "pass", "continue", "del"),
            ("What name denotes a function's explanatory string?", "Docstring", "Decorator", "Generator", "Traceback"),
            ("Which expression creates an anonymous function?", "lambda x: x", "def x", "yield x", "import x"),
            ("What does a function gain from accepting inputs?", "Reuse with different values", "Global variables", "Fewer keywords", "Automatic logging"),
        )
        questions = [
            {
                "question_number": number, "skill": "python", "topic": "Python functions",
                "difficulty_level": 1, "question_type": "conceptual", "question_text": question,
                "options": dict(zip("ABCD", options)), "correct_answer": "A",
                "explanation": f"The correct answer is {options[0]}.",
            }
            for number, (question, *options) in enumerate(prompts, 1)
        ]
        self.opener.open.side_effect = [completion(json.dumps({
            "assessment_metadata": ASSESSMENT_METADATA, "questions": questions,
        }))]

        result = self.client.post(reverse("assessment-generate"), {}, format="json")

        self.assertEqual(result.status_code, 201, result.data)
        assessment = Assessment.objects.get(student=self.student)
        self.assertEqual(assessment.questions.count(), 10)
        self.assertEqual(assessment.ai_model, "deepseek-flash")
        self.assertEqual(result.data["daily_usage"]["tests_used"], 1)
        self.assertTrue(all(question["answer"] is None for question in result.data["questions"]))
        self.assertEqual(self.opener.open.call_count, 1)
        assert_deepseek_payload(self, self.opener.open.call_args.args[0], ["assessment_metadata", "questions"])

    def test_invalid_content_and_total_provider_failure_do_not_consume_an_attempt(self):
        invalid_assessment = json.dumps({"assessment_metadata": ASSESSMENT_METADATA, "questions": []})
        cases = (
            ([completion("not JSON"), completion(invalid_assessment), completion(invalid_assessment)],
             "AI_GENERATION_FAILED", ["api.deepseek.com", "api.deepseek.com", "openrouter.ai"]),
            ([rejected(503), rejected(503)], "AI_UNAVAILABLE", ["api.deepseek.com", "openrouter.ai"]),
        )
        for provider_responses, error_code, expected_hosts in cases:
            with self.subTest(error_code=error_code):
                self.opener.reset_mock()
                self.opener.open.side_effect = provider_responses
                before = self.client.get(reverse("assessment-daily-usage")).json()

                with self.assertLogs("maverick.ai") as logs:
                    result = self.client.post(reverse("assessment-generate"), {}, format="json")

                self.assertEqual(result.status_code, 503)
                self.assertEqual(result.data["error_code"], error_code)
                self.assertTrue(result.data["generation_failed"])
                self.assertEqual(self.client.get(reverse("assessment-daily-usage")).json(), before)
                self.assertEqual(before["tests_used"], 0)
                self.assertFalse(Assessment.objects.filter(student=self.student).exists())
                self.assertFalse(GenerationLease.objects.filter(student=self.student).exists())
                self.assertEqual(
                    [call.args[0].host for call in self.opener.open.call_args_list], expected_hosts,
                )
                if error_code == "AI_GENERATION_FAILED":
                    errors = [record.ai_error for record in logs.records if getattr(record, "ai_event", None) == "invalid_output"]
                    self.assertEqual(errors, ["malformed_json", "validation", "validation"])


class RoadmapAndTopicProviderCompatibilityTests(TestCase):
    def setUp(self):
        self.opener = Mock()
        self.enterContext(patch.dict(os.environ, PROVIDER_ENV))
        self.enterContext(patch("apps.ai_engine.openrouter.build_opener", return_value=self.opener))

    def test_roadmap_generation_uses_deepseek_and_stores_valid_checkpoints(self):
        checkpoints = [
            {
                "checkpoint_number": number, "title": title, "description": f"Practice {title} concepts.",
                "duration_days": 4 + number, "topics": [f"{title} basics", f"{title} practice", f"{title} debugging"],
                "learning_objectives": ["Explain the concepts", "Complete an exercise"], "skill_keys": ["python"],
                "prerequisites": [number - 1] if number > 1 else [],
                "suggested_activities": ["Complete a practice exercise"],
                "assessment_scope": f"Questions about {title}", "expected_outcomes": ["Show a working example"],
            }
            for number, title in enumerate(["Functions", "HTTP", "Databases", "Testing"], 1)
        ]
        self.opener.open.side_effect = [completion(json.dumps({
            "role_description": "Build and test backend services.", "checkpoints": checkpoints,
        }))]

        roadmap = roadmap_services.generate_template("backend_developer")

        self.assertEqual(roadmap.ai_model, "deepseek-flash")
        self.assertEqual(list(roadmap.checkpoints.order_by("order").values_list("order", flat=True)), [1, 2, 3, 4])
        self.assertEqual(roadmap.total_duration_days, 26)
        self.assertEqual(self.opener.open.call_count, 1)
        assert_deepseek_payload(self, self.opener.open.call_args.args[0], ["role_description", "checkpoints"])

    def test_learning_topic_planning_accepts_valid_topics_and_filters_untrusted_text(self):
        self.opener.open.side_effect = [completion(json.dumps({
            "items": [{"key": 0, "topics": ["Function arguments", "https://example.invalid", "Return values"]}],
        }))]
        plan = SimpleNamespace(role_key="backend_developer", selected=[("python", "beginner")])

        stats = ensure_topic_plans([plan])

        self.assertEqual(stats.generated, 1)
        topic_plan = TopicPlan.objects.get(role="backend_developer", skill="python", level="beginner")
        self.assertEqual(topic_plan.ai_model, "deepseek-flash")
        self.assertEqual(topic_plan.topics, ["Function arguments", "Return values"])
        self.assertEqual(self.opener.open.call_count, 1)
        assert_deepseek_payload(self, self.opener.open.call_args.args[0], ["items"])
