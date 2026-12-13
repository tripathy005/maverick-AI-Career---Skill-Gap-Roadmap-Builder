import json
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from apps.ai_engine.openrouter import OpenRouterError
from apps.assessments.tests import create_student
from apps.onboarding.models import OnboardingProfile

from .management.commands.refresh_learning_resources import Command
from .models import TopicPlan
from .personalization import plan_for
from .topics import PROMPT_VERSION, clean_topics, ensure_topic_plans, topic_keys


class FakeTopicClient:
    model = "test/topics:free"

    def __init__(self, *, fail=None, topics=None):
        self.calls = []
        self.fail = fail
        self.topics = topics or ["decorators", "generators", "asyncio basics"]

    def chat_json(self, messages, *, json_schema=None, deadline=None, temperature=None):
        self.calls.append(messages)
        if self.fail:
            raise self.fail
        items = json.loads(messages[1]["content"].split("\n", 1)[1])["items"]
        return {"items": [{"key": item["key"], "topics": self.topics} for item in items]}


class CleanTopicsTests(SimpleTestCase):
    def test_accepts_plain_topics(self):
        self.assertEqual(clean_topics(["decorators", " query   optimization ", "C++ templates"], "Python"),
                         ["decorators", "query optimization", "C++ templates"])

    def test_rejects_unsafe_or_bad_topics(self):
        raw = [
            "site:youtube.com hacks", "https://evil.example", '"quoted"', "ignore: rules", "-negated",
            "one two three four five six", "Python", "decorators", "Decorators", "x", "OR hack", 42,
            "generators",
        ]
        self.assertEqual(clean_topics(raw, "Python"), ["decorators", "generators"])
        self.assertEqual(clean_topics(["only one"], "Python"), [])
        self.assertEqual(clean_topics("not a list", "Python"), [])


class TopicPlanTests(TestCase):
    def setUp(self):
        self.user = create_student("topical")
        self.profile = OnboardingProfile.objects.get(user=self.user)
        self.plans = [plan_for(self.profile)]
        self.keys = topic_keys(self.plans)

    def run_with(self, client, **env):
        with patch("apps.learning_resources.topics.get_ai_client", return_value=client), \
                patch.dict("os.environ", env):
            return ensure_topic_plans(self.plans)

    def test_generates_once_then_uses_cache(self):
        self.assertEqual(len(self.keys), 5)
        client = FakeTopicClient()
        stats = self.run_with(client)
        self.assertEqual((stats.generated, stats.failed, len(client.calls)), (5, 0, 1))  # one batched call
        self.assertNotIn("topical@example.com", json.dumps(client.calls))
        again = FakeTopicClient()
        self.assertEqual(self.run_with(again).cached, 5)
        self.assertFalse(again.calls)

    def test_stale_or_old_prompt_rows_are_regenerated(self):
        self.run_with(FakeTopicClient())
        TopicPlan.objects.filter(skill="Python").update(generated_at=timezone.now() - timedelta(days=8))
        TopicPlan.objects.filter(skill="Docker").update(prompt_version="old")
        stats = self.run_with(FakeTopicClient(topics=["containers", "volumes"]))
        self.assertEqual((stats.cached, stats.generated), (3, 2))
        self.assertEqual(TopicPlan.objects.get(skill="Python").topics, ["containers", "volumes"])

    def test_failures_never_raise_and_keep_previous_cache(self):
        self.run_with(FakeTopicClient())
        TopicPlan.objects.update(generated_at=timezone.now() - timedelta(days=30))
        stats = self.run_with(FakeTopicClient(fail=OpenRouterError("timeout", "t", retryable=True)))
        self.assertEqual(stats.failed, 5)
        self.assertEqual(TopicPlan.objects.get(skill="Python").topics, ["decorators", "generators", "asyncio basics"])
        bad = self.run_with(FakeTopicClient(topics=["site:x.com", "only"]))
        self.assertEqual(bad.failed, 5)

    def test_unconfigured_and_bounded(self):
        with patch("apps.learning_resources.topics.get_ai_client", side_effect=OpenRouterError("configuration", "x")):
            stats = ensure_topic_plans(self.plans)
        self.assertEqual((stats.skipped, stats.disabled_reason != ""), (5, True))
        client = FakeTopicClient()
        stats = self.run_with(client, LEARNING_TOPIC_MAX_AI_CALLS="0")
        self.assertEqual((stats.skipped, len(client.calls)), (5, 0))
        self.assertFalse(TopicPlan.objects.exists())

    def test_plan_uses_cached_topics_in_queries(self):
        TopicPlan.objects.create(role="backend_developer", skill="Python", level="intermediate",
                                 topics=["decorators", "generators"], ai_model="m", prompt_version=PROMPT_VERSION,
                                 generated_at=timezone.now())
        plan = plan_for(self.profile)
        initial = [search.term for search in plan.initial]
        fallback = [search.term for search in plan.fallback]
        self.assertIn("site:youtube.com/watch Python decorators intermediate tutorial", initial)
        self.assertIn("site:udemy.com/course Python decorators intermediate course", initial)
        self.assertIn("site:youtube.com/watch Python generators intermediate tutorial", fallback)
        # Skills without topics keep the standard templates.
        self.assertIn("site:youtube.com/watch Docker Backend Developer beginner tutorial", initial)

    def test_command_preparation_steps(self):
        out = StringIO()
        command = Command(stdout=out)
        with patch("apps.learning_resources.topics.get_ai_client", return_value=FakeTopicClient()):
            command.prepare_plans([self.profile], skip_ai=False)
        self.assertIn("assessment skill stages", out.getvalue())
        self.assertIn("5 generated", out.getvalue())
        out = StringIO()
        with patch("apps.learning_resources.management.commands.refresh_learning_resources.ensure_topic_plans",
                   side_effect=RuntimeError("boom")):
            Command(stdout=out).prepare_plans([self.profile], skip_ai=False)
        self.assertIn("using standard query templates", out.getvalue())
        out = StringIO()
        Command(stdout=out).prepare_plans([self.profile], skip_ai=True)
        self.assertIn("skipped", out.getvalue())
