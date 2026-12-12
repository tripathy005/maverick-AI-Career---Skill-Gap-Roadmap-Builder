import uuid

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models

from . import options


class OnboardingProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="onboarding_profile")
    current_status = models.CharField(max_length=32, choices=options.CURRENT_STATUSES)
    qualification = models.CharField(max_length=16, choices=options.QUALIFICATIONS)
    specialization = models.CharField(max_length=150)
    college = models.CharField(max_length=200, blank=True)
    work_experience = models.CharField(max_length=32, choices=options.WORK_EXPERIENCE)
    career_domain = models.CharField(max_length=64, choices=options.CAREER_DOMAINS)
    target_job_role = models.CharField(max_length=64, choices=options.TARGET_JOB_ROLES)
    career_objective = models.CharField(max_length=32, choices=options.CAREER_OBJECTIVES)
    preparation_duration = models.CharField(max_length=16, choices=options.PREPARATION_DURATIONS)
    has_previous_projects = models.BooleanField()
    tools_and_technologies = ArrayField(models.CharField(max_length=80), default=list, blank=True)
    certifications = ArrayField(models.CharField(max_length=200), default=list, blank=True)
    completed = models.BooleanField(default=False, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class Knowledge(models.Model):
    class Category(models.TextChoices):
        LANGUAGE = "programming_languages", "Programming language"
        SKILL = "technical_skills", "Technical skill"

    profile = models.ForeignKey(OnboardingProfile, on_delete=models.CASCADE, related_name="knowledge")
    category = models.CharField(max_length=24, choices=Category.choices)
    name = models.CharField(max_length=80)
    normalized_name = models.CharField(max_length=240, editable=False)
    proficiency = models.CharField(max_length=16, choices=options.PROFICIENCIES)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "category", "normalized_name"], name="onboarding_unique_knowledge_name",
            ),
        ]


class PreviousProject(models.Model):
    profile = models.ForeignKey(OnboardingProfile, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField(max_length=150)
    description = models.CharField(max_length=2000)
    technologies_used = ArrayField(models.CharField(max_length=80), default=list, blank=True)

    class Meta:
        ordering = ["pk"]


class UploadedDocument(models.Model):
    """Metadata for a private S3 object owned by a user. The file itself lives only in S3."""

    s3_key = models.CharField(max_length=512, unique=True, editable=False)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class Resume(UploadedDocument):
    """At most one resume per user. A new upload replaces the previous one."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="resume")
    updated_at = models.DateTimeField(auto_now=True)


class Certificate(UploadedDocument):
    """An uploaded certificate file. Users may add these at any time."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="certificate_files")

    class Meta:
        ordering = ["-uploaded_at", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["user", "sha256"], name="onboarding_unique_certificate_file"),
        ]
