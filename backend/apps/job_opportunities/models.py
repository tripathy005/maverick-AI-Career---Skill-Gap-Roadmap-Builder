import uuid

from django.db import models


class JobRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField(max_length=130)
    status = models.CharField(max_length=24, default="running")
    failure_code = models.CharField(max_length=32, blank=True)
    query_count = models.PositiveIntegerField(default=0)
    job_count = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)


class JobCollectionState(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    run = models.ForeignKey(JobRun, null=True, on_delete=models.PROTECT)
    lease_until = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="jobs_single_state")]


class Job(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=240)
    company = models.CharField(max_length=200)
    location = models.CharField(max_length=240, blank=True)
    employment_type = models.CharField(max_length=16, db_index=True)
    work_mode = models.CharField(max_length=8, db_index=True)
    experience_level = models.CharField(max_length=16, db_index=True)
    availability = models.CharField(max_length=8, db_index=True)
    salary_min = models.DecimalField(max_digits=14, decimal_places=2, null=True)
    salary_max = models.DecimalField(max_digits=14, decimal_places=2, null=True)
    currency = models.CharField(max_length=3, blank=True)
    posted_at = models.DateTimeField(null=True, db_index=True)
    application_deadline = models.DateTimeField(null=True)
    first_collected_at = models.DateTimeField()
    last_collected_at = models.DateTimeField(db_index=True)
    last_verified_at = models.DateTimeField(null=True)
    latest_snapshot = models.ForeignKey("JobSnapshot", null=True, related_name="+", on_delete=models.PROTECT)


class JobIdentity(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    job = models.ForeignKey(Job, on_delete=models.CASCADE)


class JobSnapshot(models.Model):
    job = models.ForeignKey(Job, on_delete=models.PROTECT)
    run = models.ForeignKey(JobRun, on_delete=models.PROTECT)
    details = models.JSONField()
    provider_metadata = models.JSONField(default=dict)
    search_queries = models.JSONField(default=list)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "run"], name="jobs_unique_snapshot")]


class JobRole(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="role_links")
    career_domain = models.CharField(max_length=64)
    job_role = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["career_domain", "job_role", "job"], name="jobs_unique_role",
        )]


class JobSkill(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="skill_links")
    skill = models.CharField(max_length=80)
    requirement = models.CharField(max_length=9)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "skill"], name="jobs_unique_skill")]
        indexes = [models.Index(fields=["skill", "job"])]


class JobRecommendation(models.Model):
    profile = models.ForeignKey("onboarding.OnboardingProfile", on_delete=models.CASCADE)
    snapshot = models.ForeignKey(JobSnapshot, on_delete=models.PROTECT)
    run = models.ForeignKey(JobRun, on_delete=models.PROTECT)
    profile_updated_at = models.DateTimeField()
    rank = models.PositiveIntegerField()
    match = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "run", "rank"], name="jobs_unique_rank")]


class JobRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        RUNNING = "running"
        COMPLETED = "completed"
        INSUFFICIENT = "insufficient_results"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    key = models.CharField(max_length=64)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["key"], condition=models.Q(status__in=["pending", "running"]), name="jobs_unique_active_request",
        )]


class JobSubscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey("onboarding.OnboardingProfile", on_delete=models.CASCADE)
    request = models.ForeignKey(JobRequest, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "request"], name="jobs_unique_subscription")]

