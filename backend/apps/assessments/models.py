import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.onboarding.options import TARGET_JOB_ROLES

from .constants import MAX_DIFFICULTY, MIN_DIFFICULTY, QUESTION_COUNT, QUESTION_TYPES

OPTION_CHOICES = [(key, key) for key in "ABCD"]


class Assessment(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assessments")
    target_role = models.CharField(max_length=64, choices=TARGET_JOB_ROLES)
    career_domain = models.CharField(max_length=64)
    # 1-based count of successfully generated assessments for this student and role.
    sequence_number = models.PositiveIntegerField()
    previous_assessment = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    # The roadmap checkpoint whose topics scoped this assessment. Null for assessments created before roadmaps.
    checkpoint = models.ForeignKey(
        "roadmaps.RoadmapCheckpointTemplate", null=True, blank=True, on_delete=models.PROTECT, related_name="+",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS)
    difficulty_level = models.PositiveSmallIntegerField()
    difficulty_label = models.CharField(max_length=20)
    difficulty_algorithm_version = models.CharField(max_length=32)
    ai_model = models.CharField(max_length=120)
    prompt_version = models.CharField(max_length=32)
    total_questions = models.PositiveSmallIntegerField(default=QUESTION_COUNT)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "target_role", "sequence_number"], name="assessment_unique_role_sequence",
            ),
            models.CheckConstraint(
                condition=Q(difficulty_level__gte=MIN_DIFFICULTY, difficulty_level__lte=MAX_DIFFICULTY),
                name="assessment_difficulty_range",
            ),
            models.CheckConstraint(condition=Q(sequence_number__gte=1), name="assessment_sequence_positive"),
        ]
        indexes = [
            models.Index(fields=["student", "created_at"], name="assessment_student_created"),
            models.Index(fields=["student", "target_role", "-sequence_number"], name="assessment_student_role_seq"),
            models.Index(fields=["student", "status"], name="assessment_student_status"),
            models.Index(fields=["student", "checkpoint", "status"], name="assessment_student_checkpoint"),
        ]


class AssessmentQuestion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="questions")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    target_role = models.CharField(max_length=64)
    question_number = models.PositiveSmallIntegerField()
    skill = models.CharField(max_length=80)
    # One of the checkpoint's approved topics. Blank for assessments created before roadmaps.
    topic = models.CharField(max_length=80, blank=True, default="")
    question_type = models.CharField(max_length=20, choices=QUESTION_TYPES)
    difficulty_level = models.PositiveSmallIntegerField()
    question_text = models.TextField()
    options = models.JSONField()
    # Protected fields: never serialized before the assessment is submitted.
    correct_answer = models.CharField(max_length=1, choices=OPTION_CHOICES)
    explanation = models.TextField()
    fingerprint = models.CharField(max_length=64)

    class Meta:
        ordering = ["question_number"]
        constraints = [
            models.UniqueConstraint(fields=["assessment", "question_number"], name="question_unique_number"),
            # Repeats are blocked against the immediately preceding exam only (generation.py),
            # so there is no lifetime uniqueness constraint on the fingerprint.
            models.CheckConstraint(
                condition=Q(question_number__gte=1, question_number__lte=QUESTION_COUNT),
                name="question_number_range",
            ),
            models.CheckConstraint(condition=Q(correct_answer__in=list("ABCD")), name="question_correct_answer_valid"),
        ]
        indexes = [models.Index(fields=["student", "target_role"], name="question_student_role")]


class StudentAnswer(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="answers")
    question = models.OneToOneField(AssessmentQuestion, on_delete=models.CASCADE, related_name="answer")
    selected_option = models.CharField(max_length=1, choices=OPTION_CHOICES)
    is_correct = models.BooleanField()
    submitted_at = models.DateTimeField()

    class Meta:
        ordering = ["question__question_number"]


class AssessmentResult(models.Model):
    assessment = models.OneToOneField(Assessment, on_delete=models.CASCADE, related_name="result")
    total_questions = models.PositiveSmallIntegerField()
    correct_answers = models.PositiveSmallIntegerField()
    incorrect_answers = models.PositiveSmallIntegerField()
    score_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    growth_points_awarded = models.DecimalField(max_digits=4, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(growth_points_awarded__gte=0, growth_points_awarded__lte=2), name="result_growth_range",
            ),
        ]


class CareerGrowth(models.Model):
    """Cumulative career growth score (0-100) for a student. Never decreases."""

    student = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="career_growth")
    score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(score__gte=0, score__lte=100), name="career_growth_score_range"),
        ]


class GrowthHistory(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="growth_history")
    # One-to-one: each assessment can contribute growth exactly once.
    assessment = models.OneToOneField(Assessment, on_delete=models.CASCADE, related_name="growth_entry")
    target_role = models.CharField(max_length=64)
    previous_score = models.DecimalField(max_digits=5, decimal_places=2)
    growth_points = models.DecimalField(max_digits=4, decimal_places=2)
    new_score = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["student", "-created_at"], name="growth_student_created")]
        constraints = [
            models.CheckConstraint(condition=Q(new_score__gte=models.F("previous_score")), name="growth_never_decreases"),
        ]


class GenerationLease(models.Model):
    """Per-student guard so duplicate or concurrent generate requests do not run in parallel."""

    student = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    token = models.UUIDField()
    expires_at = models.DateTimeField()


class SkillStage(models.Model):
    """Assessment-demonstrated learning stage for one skill, recomputed by the daily refresh.

    `level` is the level to learn next (not a certification of mastery). It is derived only
    from submitted assessment answers and replaces the self-reported level in search planning.
    """

    class Level(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="skill_stages")
    target_role = models.CharField(max_length=64)
    skill = models.CharField(max_length=80)
    level = models.CharField(max_length=16, choices=Level.choices)
    mastered_level = models.CharField(max_length=16, choices=Level.choices, blank=True)
    weak = models.BooleanField(default=False)
    questions_answered = models.PositiveIntegerField()
    correct_answers = models.PositiveIntegerField()
    computed_at = models.DateTimeField()

    class Meta:
        ordering = ["skill"]
        constraints = [
            models.UniqueConstraint(fields=["student", "skill"], name="skill_stage_unique_student_skill"),
        ]
        indexes = [models.Index(fields=["student", "target_role"], name="skill_stage_student_role")]
