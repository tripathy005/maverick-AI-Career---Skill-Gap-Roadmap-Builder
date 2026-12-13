import json
from datetime import timedelta

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from apps.learning_resources.personalization import plan_for
from apps.onboarding.models import OnboardingProfile

from .models import Assessment, AssessmentQuestion, SkillStage, StudentAnswer
from .skill_stages import refresh_skill_stages, stage_from_answers
from .tests import AssessmentApiBase, create_student, make_payload
from .validation import InvalidAssessment, canonical_skill, validate_assessment


class StageRuleTests(SimpleTestCase):
    def test_mastered_tier_moves_to_next_level(self):
        stage = stage_from_answers([(1, True), (2, True), (3, True), (2, False)])
        self.assertEqual((stage["level"], stage["mastered_level"], stage["weak"]), ("intermediate", "beginner", False))
        stage = stage_from_answers([(5, True)] * 3 + [(1, True)] * 3)
        self.assertEqual(stage["level"], "advanced")
        self.assertEqual(stage_from_answers([(9, True)] * 4)["level"], "advanced")

    def test_struggling_and_weak(self):
        stage = stage_from_answers([(1, False), (2, True), (3, False), (1, False)])
        self.assertEqual((stage["level"], stage["mastered_level"], stage["weak"]), ("beginner", "", True))
        stage = stage_from_answers([(4, False), (5, True), (6, False)])
        self.assertEqual(stage["level"], "intermediate")

    def test_needs_minimum_evidence(self):
        self.assertIsNone(stage_from_answers([(1, True), (2, True)]))
        # Enough answers overall but no tier with three: stay at the lowest attempted tier.
        self.assertEqual(stage_from_answers([(2, True), (5, True), (8, True)])["level"], "beginner")


class CanonicalSkillTests(SimpleTestCase):
    def test_mapping(self):
        allowed = ["Python", "React", "React Native", "C", "C++", "REST APIs"]
        self.assertEqual(canonical_skill("python", allowed), "Python")
        self.assertEqual(canonical_skill("Python Fundamentals", allowed), "Python")
        self.assertEqual(canonical_skill("React Native navigation", allowed), "React Native")
        self.assertEqual(canonical_skill("C++ memory management", allowed), "C++")
        self.assertEqual(canonical_skill("problem solving", allowed), "Problem Solving")
        with self.assertRaises(InvalidAssessment):
            canonical_skill("Kubernetes", allowed)

    def test_validation_canonicalizes_or_rejects(self):
        payload = make_payload()
        payload["questions"][0]["skill"] = "Python Fundamentals"
        questions = validate_assessment(payload, requested_difficulty=1, allowed_skills=["Python", "Docker", "Django", "REST APIs"])
        self.assertEqual(questions[0]["skill"], "Python")
        payload["questions"][0]["skill"] = "Underwater Basket Weaving"
        with self.assertRaises(InvalidAssessment):
            validate_assessment(payload, requested_difficulty=1, allowed_skills=["Python"])


class GenerationSkillTests(AssessmentApiBase):
    def test_prompt_lists_allowed_skills_and_questions_store_canonical_names(self):
        payload = make_payload()
        payload["questions"][0]["skill"] = "Python Fundamentals"
        self.assertEqual(self.generate(payload).status_code, 201)
        context = json.loads(self.fake.calls[0][1]["content"].split("student_context = ", 1)[1])
        self.assertIn("Python", context["allowed_skills"])
        self.assertIn("Problem Solving", context["supporting_skills"])
        self.assertEqual(AssessmentQuestion.objects.get(question_number=1).skill, "Python")
        self.assertEqual(Assessment.objects.get().prompt_version, "assessment-v2")


def completed_assessment(user, role, answers, sequence):
    """answers: list of (skill, difficulty, is_correct)."""
    now = timezone.now() - timedelta(hours=10 - sequence)
    assessment = Assessment.objects.create(
        student=user, target_role=role, career_domain="software_development", sequence_number=sequence,
        status=Assessment.Status.COMPLETED, difficulty_level=answers[0][1], difficulty_label="x",
        difficulty_algorithm_version="linear-v1", ai_model="m", prompt_version="p", started_at=now,
        submitted_at=now, expires_at=now + timedelta(hours=1),
    )
    for number, (skill, difficulty, correct) in enumerate(answers, start=1):
        question = AssessmentQuestion.objects.create(
            assessment=assessment, student=user, target_role=role, question_number=number, skill=skill,
            question_type="scenario", difficulty_level=difficulty, question_text=f"q {sequence} {number}",
            options={k: k for k in "ABCD"}, correct_answer="A", explanation="e", fingerprint=f"{sequence}-{number}",
        )
        StudentAnswer.objects.create(
            assessment=assessment, question=question, selected_option="A" if correct else "B",
            is_correct=correct, submitted_at=now,
        )
    return assessment


class SkillStageRefreshTests(TestCase):
    def setUp(self):
        self.user = create_student("stager")
        self.profile = OnboardingProfile.objects.get(user=self.user)

    def test_refresh_and_plan_uses_demonstrated_levels(self):
        completed_assessment(self.user, "backend_developer", [
            ("Python", 1, True), ("Python", 2, True), ("Python", 3, True), ("Python", 2, True),
            ("SQL", 2, False), ("SQL", 3, False), ("SQL", 1, True),
            ("Problem Solving", 2, True), ("Django", 2, True), ("Unmapped Thing", 2, True),
        ], 1)
        completed_assessment(self.user, "data_scientist", [("Docker", 1, True)] * 3, 1)
        self.assertEqual(refresh_skill_stages([self.profile]), 2)
        stages = {stage.skill: stage for stage in SkillStage.objects.filter(student=self.user)}
        self.assertEqual(set(stages), {"Python", "SQL"})
        self.assertEqual((stages["Python"].level, stages["Python"].weak), ("intermediate", False))
        self.assertEqual((stages["SQL"].level, stages["SQL"].weak), ("beginner", True))

        plan = plan_for(self.profile)
        self.assertEqual(plan.skills["Python"], "intermediate")
        self.assertEqual(plan.selected[0], ("SQL", "beginner"))  # weak skills are searched first
        self.assertIn("site:youtube.com/watch Python Backend Developer intermediate tutorial",
                      [search.term for search in plan.initial])

    def test_refresh_replaces_old_rows_and_ignores_incomplete_assessments(self):
        completed_assessment(self.user, "backend_developer", [("Python", 1, True)] * 3, 1)
        refresh_skill_stages([self.profile])
        Assessment.objects.update(status=Assessment.Status.EXPIRED)
        self.assertEqual(refresh_skill_stages([self.profile]), 0)
        self.assertFalse(SkillStage.objects.exists())
        self.assertEqual(plan_for(self.profile).skills["Python"], "intermediate")  # self-reported again
