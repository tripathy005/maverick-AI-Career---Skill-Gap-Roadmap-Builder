"""Roadmap template reuse/generation and student enrollment.

Flow for "Create Career": resolve the student's catalog role, reuse the published template for
that role or generate one (AI call with no database locks held, under a per-role lease), then
create or reactivate the student's own enrollment. Templates are stored only when complete.
"""
import logging
import os
import uuid
from datetime import timedelta
from time import monotonic

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from apps.ai_engine.openrouter import OpenRouterClient, OpenRouterError
from apps.onboarding import options as onboarding_options
from apps.onboarding.models import OnboardingProfile

from .constants import PROMPT_VERSION
from .models import (
    CareerRoadmapTemplate,
    CheckpointProgress,
    RoadmapCheckpointTemplate,
    RoadmapEnrollment,
    RoadmapGenerationLease,
)
from .prompts import build_messages, response_json_schema
from .validation import InvalidRoadmap, validate_roadmap
from .vocabulary import ROLE_DOMAINS, ROLE_LABELS, normalize_role, role_focus_skills, skill_vocabulary

logger = logging.getLogger("maverick.roadmaps")
User = get_user_model()


class RoadmapRejected(Exception):
    def __init__(self, error_code, message, status):
        self.error_code = error_code
        self.status = status
        super().__init__(message)


def _bounded_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be an integer.") from None
    if not minimum <= value <= maximum:
        raise ImproperlyConfigured(f"{name} must be between {minimum} and {maximum}.")
    return value


def generation_timeout_seconds():
    # Stays below gunicorn's 120-second worker timeout because generation runs inside the request.
    return _bounded_int("ROADMAP_GENERATION_TIMEOUT_SECONDS", 90, 10, 110)


def max_generation_attempts():
    return _bounded_int("ROADMAP_MAX_GENERATION_ATTEMPTS", 2, 1, 5)


def get_ai_client():
    return OpenRouterClient.from_environment()


def published_template(role_key):
    return CareerRoadmapTemplate.objects.filter(
        role_key=role_key, status=CareerRoadmapTemplate.Status.PUBLISHED,
    ).first()


# ---------------------------------------------------------------- template generation

def _acquire_lease(role_key, seconds):
    now = timezone.now()
    token = uuid.uuid4()
    try:
        with transaction.atomic():
            lease = RoadmapGenerationLease.objects.select_for_update().filter(role_key=role_key).first()
            if lease is not None and lease.expires_at > now:
                return None
            RoadmapGenerationLease.objects.update_or_create(
                role_key=role_key, defaults={"token": token, "expires_at": now + timedelta(seconds=seconds)},
            )
    except IntegrityError:  # another request inserted the lease first
        return None
    return token


def _release_lease(role_key, token):
    RoadmapGenerationLease.objects.filter(role_key=role_key, token=token).delete()


def generate_template(role_key, *, new_version=False):
    """Return the published template for `role_key`, generating it with AI when none exists.

    With `new_version=True` a new version is always generated; the current one is retired and
    existing enrollments keep the version they started with.
    """
    if role_key not in ROLE_LABELS:
        raise RoadmapRejected("INVALID_ROLE", "Choose a career role from the supported list.", 400)
    if not new_version:
        existing = published_template(role_key)
        if existing is not None:
            return existing
    timeout = generation_timeout_seconds()
    token = _acquire_lease(role_key, timeout + 30)
    if token is None:
        raise RoadmapRejected(
            "ROADMAP_GENERATION_IN_PROGRESS",
            "This career roadmap is being created right now. Please try again in a minute.", 409,
        )
    try:
        if not new_version:
            existing = published_template(role_key)  # published by another request meanwhile
            if existing is not None:
                return existing
        roadmap, model_name = _generate(role_key, timeout)
        return _publish(role_key, roadmap, model_name)
    finally:
        _release_lease(role_key, token)


def _generate(role_key, timeout):
    try:
        client = get_ai_client()
    except OpenRouterError:
        logger.error("AI provider is not configured.")
        raise RoadmapRejected("AI_UNAVAILABLE", "Roadmap creation is temporarily unavailable.", 503) from None
    vocabulary = skill_vocabulary()
    domain = ROLE_DOMAINS.get(role_key, "")
    request = {
        "target_role": ROLE_LABELS[role_key],
        "career_domain": dict(onboarding_options.CAREER_DOMAINS).get(domain, ""),
        "allowed_skills": vocabulary,
        "focus_skills": role_focus_skills(role_key),
    }
    deadline = monotonic() + timeout
    for attempt in range(1, max_generation_attempts() + 1):
        if monotonic() >= deadline - 2:
            break
        try:
            payload = client.chat_json(
                build_messages(request), json_schema=response_json_schema(vocabulary), deadline=deadline,
                temperature=0.4,
            )
        except OpenRouterError as error:
            logger.warning("Roadmap generation provider failure.", extra={"ai_error": error.code, "attempt": attempt})
            if error.code == "malformed_json" or (error.code == "invalid_response" and monotonic() < deadline - 5):
                continue
            raise RoadmapRejected(
                "AI_RATE_LIMITED" if error.code == "rate_limited" else "AI_UNAVAILABLE",
                "Roadmap creation is temporarily unavailable. Please try again shortly.", 503,
            ) from None
        try:
            return validate_roadmap(payload, allowed_skills=vocabulary), client.model
        except InvalidRoadmap as error:
            logger.warning("AI roadmap failed validation.", extra={"reason": str(error), "attempt": attempt})
    raise RoadmapRejected(
        "AI_GENERATION_FAILED", "We could not create a valid roadmap right now. Please try again.", 503,
    )


def _publish(role_key, roadmap, model_name):
    now = timezone.now()
    try:
        with transaction.atomic():
            latest = CareerRoadmapTemplate.objects.filter(role_key=role_key).aggregate(version=Max("version"))
            CareerRoadmapTemplate.objects.filter(
                role_key=role_key, status=CareerRoadmapTemplate.Status.PUBLISHED,
            ).update(status=CareerRoadmapTemplate.Status.RETIRED, updated_at=now)
            template = CareerRoadmapTemplate.objects.create(
                role_key=role_key,
                display_role=ROLE_LABELS[role_key],
                description=roadmap["description"],
                version=(latest["version"] or 0) + 1,
                total_duration_days=roadmap["total_duration_days"],
                ai_model=model_name,
                prompt_version=PROMPT_VERSION,
                published_at=now,
            )
            RoadmapCheckpointTemplate.objects.bulk_create([
                RoadmapCheckpointTemplate(roadmap=template, **checkpoint) for checkpoint in roadmap["checkpoints"]
            ])
    except IntegrityError:
        logger.warning("Roadmap publication hit an integrity constraint.")
        raise RoadmapRejected("ROADMAP_CONFLICT", "Please try creating your roadmap again.", 409) from None
    return template


# ---------------------------------------------------------------- enrollment

def completed_profile(student):
    profile = OnboardingProfile.objects.filter(user=student, completed=True).first()
    if profile is None:
        raise RoadmapRejected("ONBOARDING_REQUIRED", "Complete your onboarding profile first.", 400)
    return profile


def resolve_role(profile, requested):
    """The roadmap role is the profile's target role. A requested role must name the same role."""
    if requested is None:
        return profile.target_job_role
    role_key = normalize_role(requested)
    if role_key is None:
        raise RoadmapRejected("INVALID_ROLE", "Choose a career role from the supported list.", 400)
    if role_key != profile.target_job_role:
        raise RoadmapRejected(
            "TARGET_ROLE_MISMATCH",
            "Roadmaps are created for the target role in your profile. Update your profile to change it.", 400,
        )
    return role_key


def active_enrollment(student):
    return (
        RoadmapEnrollment.objects.filter(student=student)
        .exclude(status=RoadmapEnrollment.Status.INACTIVE)
        .select_related("template").order_by("-started_at").first()
    )


def create_or_get_roadmap(student, requested_role=None):
    """Return (enrollment, created). Reuses the shared template; progress is always the student's own."""
    profile = completed_profile(student)
    role_key = resolve_role(profile, requested_role)
    existing = RoadmapEnrollment.objects.filter(student=student, role_key=role_key).first()
    if existing is not None and existing.status != RoadmapEnrollment.Status.INACTIVE:
        return existing, False
    template = existing.template if existing is not None else generate_template(role_key)
    return _enroll(student, role_key, template)


def _enroll(student, role_key, template):
    now = timezone.now()
    try:
        with transaction.atomic():
            User.objects.select_for_update().only("pk").get(pk=student.pk)
            enrollment = RoadmapEnrollment.objects.filter(student=student, role_key=role_key).first()
            if enrollment is not None and enrollment.status != RoadmapEnrollment.Status.INACTIVE:
                return enrollment, False
            # Only one roadmap is active at a time; another role's progress is kept, not deleted.
            RoadmapEnrollment.objects.filter(student=student, status=RoadmapEnrollment.Status.ACTIVE).update(
                status=RoadmapEnrollment.Status.INACTIVE, updated_at=now,
            )
            if enrollment is not None:
                finished = not enrollment.checkpoint_progress.exclude(
                    status=CheckpointProgress.Status.COMPLETED,
                ).exists()
                enrollment.status = (
                    RoadmapEnrollment.Status.COMPLETED if finished else RoadmapEnrollment.Status.ACTIVE
                )
                enrollment.save(update_fields=["status", "updated_at"])
                return enrollment, False
            enrollment = RoadmapEnrollment.objects.create(
                student=student, role_key=role_key, template=template, started_at=now,
            )
            checkpoints = list(template.checkpoints.order_by("order"))
            CheckpointProgress.objects.bulk_create([
                CheckpointProgress(
                    enrollment=enrollment, checkpoint=checkpoint,
                    status=CheckpointProgress.Status.ACTIVE if index == 0 else CheckpointProgress.Status.UPCOMING,
                    started_at=now if index == 0 else None,
                )
                for index, checkpoint in enumerate(checkpoints)
            ])
    except IntegrityError:
        logger.warning("Roadmap enrollment hit an integrity constraint.")
        raise RoadmapRejected("ROADMAP_CONFLICT", "Please try creating your roadmap again.", 409) from None
    return enrollment, True


def active_checkpoint(student, role_key):
    """Return (enrollment, CheckpointProgress) for the student's active roadmap of `role_key`.

    Raises RoadmapRejected when the student has no roadmap for that role or has completed it.
    """
    enrollment = RoadmapEnrollment.objects.filter(
        student=student, role_key=role_key,
    ).exclude(status=RoadmapEnrollment.Status.INACTIVE).first()
    if enrollment is None:
        raise RoadmapRejected(
            "ROADMAP_REQUIRED", "Create your career roadmap first. Assessments follow your active checkpoint.", 409,
        )
    progress = (
        CheckpointProgress.objects.filter(enrollment=enrollment, status=CheckpointProgress.Status.ACTIVE)
        .select_related("checkpoint").first()
    )
    if progress is None:
        raise RoadmapRejected(
            "ROADMAP_COMPLETED", "You have completed every checkpoint in your roadmap.", 409,
        )
    return enrollment, progress
