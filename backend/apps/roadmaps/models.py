"""Shared role roadmap templates and each student's individual roadmap progress.

Templates (CareerRoadmapTemplate, RoadmapCheckpointTemplate) are shared by every student with
the same target role and are never modified by student activity. Enrollment and checkpoint
progress are per student. Qualifying assessment days are not stored here: they are derived
from submitted assessments linked to a checkpoint (see progress.py).
"""
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.onboarding.options import TARGET_JOB_ROLES

from .constants import MAX_CHECKPOINT_DAYS, MIN_CHECKPOINT_DAYS


class CareerRoadmapTemplate(models.Model):
    """A versioned roadmap for one catalog role. Only complete, validated roadmaps are stored."""

    class Status(models.TextChoices):
        PUBLISHED = "published", "Published"
        RETIRED = "retired", "Retired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role_key = models.CharField(max_length=64, choices=TARGET_JOB_ROLES)
    display_role = models.CharField(max_length=100)
    description = models.TextField()
    version = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PUBLISHED)
    total_duration_days = models.PositiveIntegerField()
    ai_model = models.CharField(max_length=120)
    prompt_version = models.CharField(max_length=32)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField()

    class Meta:
        ordering = ["role_key", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["role_key", "version"], name="roadmap_unique_role_version"),
            # At most one published version per role; older versions are retired, never overwritten.
            models.UniqueConstraint(
                fields=["role_key"], condition=Q(status="published"), name="roadmap_one_published_per_role",
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="roadmap_version_positive"),
        ]


class RoadmapCheckpointTemplate(models.Model):
    """One ordered checkpoint of a shared roadmap. Its topics are the only assessment scope."""

    roadmap = models.ForeignKey(CareerRoadmapTemplate, on_delete=models.CASCADE, related_name="checkpoints")
    order = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=120)
    description = models.TextField()
    duration_days = models.PositiveSmallIntegerField()
    topics = models.JSONField()
    learning_objectives = models.JSONField()
    related_skill_keys = models.JSONField()
    # Orders of earlier checkpoints in the same roadmap.
    prerequisites = models.JSONField(default=list)
    suggested_activities = models.JSONField(default=list)
    expected_outcomes = models.JSONField(default=list)
    assessment_scope = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["roadmap", "order"]
        constraints = [
            models.UniqueConstraint(fields=["roadmap", "order"], name="checkpoint_unique_order"),
            models.CheckConstraint(condition=Q(order__gte=1), name="checkpoint_order_positive"),
            models.CheckConstraint(
                condition=Q(duration_days__gte=MIN_CHECKPOINT_DAYS, duration_days__lte=MAX_CHECKPOINT_DAYS),
                name="checkpoint_duration_range",
            ),
        ]


class RoadmapGenerationLease(models.Model):
    """Per-role guard so concurrent requests for a missing role trigger only one AI generation."""

    role_key = models.CharField(max_length=64, unique=True)
    token = models.UUIDField()
    expires_at = models.DateTimeField()


class RoadmapEnrollment(models.Model):
    """A student's individual roadmap for one role, pinned to the template version they started."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"  # the student switched to another role; progress is kept
        COMPLETED = "completed", "Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="roadmap_enrollments")
    role_key = models.CharField(max_length=64, choices=TARGET_JOB_ROLES)
    template = models.ForeignKey(CareerRoadmapTemplate, on_delete=models.PROTECT, related_name="enrollments")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    started_at = models.DateTimeField()
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "role_key"], name="enrollment_unique_student_role"),
            models.UniqueConstraint(
                fields=["student"], condition=Q(status="active"), name="enrollment_one_active_per_student",
            ),
        ]


class CheckpointProgress(models.Model):
    """A student's state for one checkpoint of their enrollment. Never stored on the shared template."""

    class Status(models.TextChoices):
        UPCOMING = "upcoming", "Upcoming"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"

    enrollment = models.ForeignKey(RoadmapEnrollment, on_delete=models.CASCADE, related_name="checkpoint_progress")
    checkpoint = models.ForeignKey(RoadmapCheckpointTemplate, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.UPCOMING)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["checkpoint__order"]
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "checkpoint"], name="progress_unique_checkpoint"),
            models.UniqueConstraint(
                fields=["enrollment"], condition=Q(status="active"), name="progress_one_active_checkpoint",
            ),
        ]
