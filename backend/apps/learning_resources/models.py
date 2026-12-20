import uuid

from django.conf import settings
from django.db import models


class CollectionRun(models.Model):
    class Status(models.TextChoices):
        COLLECTING = "collecting"
        INCOMPLETE = "incomplete"
        FAILED = "failed"
        PUBLISHED = "published"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COLLECTING)
    isolated = models.BooleanField(default=False)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)
    failure_code = models.CharField(max_length=32, blank=True)
    source_provider = models.CharField(max_length=80, blank=True)
    storage_mode = models.CharField(max_length=12, default="s3")
    raw_results = models.JSONField(default=dict, blank=True)
    manifest_checksum = models.CharField(max_length=64, blank=True)


class CollectionState(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    lease_owner = models.UUIDField(null=True)
    lease_until = models.DateTimeField(null=True)
    active_run = models.ForeignKey(CollectionRun, null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="learning_only_one_state")]


class Resource(models.Model):
    class Kind(models.TextChoices):
        VIDEO = "video"
        COURSE = "course"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=6, choices=Kind.choices)
    platform = models.CharField(max_length=24)
    external_id = models.CharField(max_length=240)
    url = models.URLField(max_length=300, unique=True)
    latest_snapshot = models.ForeignKey("ResourceSnapshot", null=True, on_delete=models.PROTECT, related_name="latest_pool_resources")
    first_collected_at = models.DateTimeField(null=True)
    last_collected_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["platform", "external_id"], name="learning_unique_external_resource"),
        ]


class ResourceSnapshot(models.Model):
    run = models.ForeignKey(CollectionRun, on_delete=models.CASCADE)
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT)
    title = models.CharField(max_length=240, blank=True)
    description = models.TextField(null=True)
    content_format = models.CharField(max_length=16, blank=True, db_index=True)
    difficulty = models.CharField(max_length=16, default="unknown", db_index=True)
    pricing = models.CharField(max_length=8, default="unknown", db_index=True)
    availability = models.CharField(max_length=16, default="unknown")
    original_url = models.URLField(max_length=1500, blank=True)
    search_query = models.CharField(max_length=320, blank=True)
    search_position = models.PositiveBigIntegerField(null=True)
    metadata = models.JSONField()
    provider_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "resource"], name="learning_unique_resource_per_run"),
        ]


class ProfileResult(models.Model):
    run = models.ForeignKey(CollectionRun, on_delete=models.CASCADE)
    profile = models.ForeignKey("onboarding.OnboardingProfile", on_delete=models.CASCADE)
    profile_updated_at = models.DateTimeField()
    career_domain = models.CharField(max_length=64, blank=True)
    job_role = models.CharField(max_length=64, blank=True)
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    video_count = models.PositiveIntegerField(default=0)
    course_count = models.PositiveIntegerField(default=0)
    insufficient = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "profile"], name="learning_unique_result_per_profile"),
        ]


class ProfilePublication(models.Model):
    profile = models.OneToOneField("onboarding.OnboardingProfile", primary_key=True, on_delete=models.CASCADE)
    result = models.OneToOneField(ProfileResult, on_delete=models.CASCADE)


class Recommendation(models.Model):
    result = models.ForeignKey(ProfileResult, on_delete=models.CASCADE, related_name="recommendations")
    snapshot = models.ForeignKey(ResourceSnapshot, on_delete=models.PROTECT)
    rank = models.PositiveIntegerField()
    matched_skills = models.JSONField()

    class Meta:
        ordering = ["rank"]
        constraints = [
            models.UniqueConstraint(fields=["result", "snapshot"], name="learning_unique_recommendation"),
            models.UniqueConstraint(fields=["result", "rank"], name="learning_unique_recommendation_rank"),
        ]

class RoleResource(models.Model):
    resource = models.ForeignKey(Resource, on_delete=models.CASCADE, related_name="role_links")
    career_domain = models.CharField(max_length=64)
    job_role = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["career_domain", "job_role", "resource"], name="learning_unique_role_resource",
        )]


class SkillResource(models.Model):
    resource = models.ForeignKey(Resource, on_delete=models.CASCADE, related_name="skill_links")
    skill = models.CharField(max_length=80)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["skill", "resource"], name="learning_unique_skill_resource")]


class CollectionRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        RUNNING = "running"
        COMPLETED = "completed"
        INSUFFICIENT = "insufficient_resources"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requirements_key = models.CharField(max_length=64)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["requirements_key"], condition=models.Q(status__in=["pending", "running"]),
            name="learning_unique_active_request",
        )]


class SearchSubscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey("onboarding.OnboardingProfile", on_delete=models.CASCADE)
    request = models.ForeignKey(CollectionRequest, on_delete=models.CASCADE, related_name="subscriptions")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "request"], name="learning_unique_search_subscription")]


class CollectedQuery(models.Model):
    """A Google query already paid for and published. Recent ones are skipped by later collections."""

    key = models.CharField(max_length=320, unique=True)
    collected_at = models.DateTimeField()


class StudentResource(models.Model):
    """One student's own state for one shared resource: saved and/or started or completed.

    Daily refreshes replace recommendations, but never these rows: a resource the student saved
    or started stays available to them until they remove it. Resource is PROTECTed, so a
    referenced resource can never be deleted.
    """

    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Not started"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learning_resources")
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="student_states")
    saved = models.BooleanField(default=False)
    saved_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NOT_STARTED)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    last_opened_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "resource"], name="learning_unique_student_resource"),
        ]
        indexes = [
            models.Index(fields=["student", "status"], name="learning_student_status"),
            models.Index(fields=["student", "saved"], name="learning_student_saved"),
        ]


class TopicPlan(models.Model):
    """Cached AI-planned next topics for one (role, skill, level), shared by every matching student."""

    role = models.CharField(max_length=64)
    skill = models.CharField(max_length=80)
    level = models.CharField(max_length=16)
    topics = models.JSONField(default=list)
    ai_model = models.CharField(max_length=120)
    prompt_version = models.CharField(max_length=32)
    generated_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "skill", "level"], name="topic_plan_unique_key"),
        ]
