import uuid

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

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["platform", "external_id"], name="learning_unique_external_resource"),
        ]


class ResourceSnapshot(models.Model):
    run = models.ForeignKey(CollectionRun, on_delete=models.CASCADE)
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT)
    metadata = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "resource"], name="learning_unique_resource_per_run"),
        ]


class ProfileResult(models.Model):
    run = models.ForeignKey(CollectionRun, on_delete=models.CASCADE)
    profile = models.ForeignKey("onboarding.OnboardingProfile", on_delete=models.CASCADE)
    profile_updated_at = models.DateTimeField()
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
