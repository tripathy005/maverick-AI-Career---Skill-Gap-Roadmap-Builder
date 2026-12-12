from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.learning_resources.provider import CollectionError, bounded_int
from apps.onboarding.models import OnboardingProfile
from apps.onboarding.options import DOMAIN_ROLES

from .collection import LEASE, execute, lock_state
from .models import JobRequest, JobSubscription
from .planning import eligible_profiles, requirements_key
from .recommendations import coverage_count

ACTIVE = (JobRequest.Status.PENDING, JobRequest.Status.RUNNING)


@transaction.atomic
def subscribe(profile, settings):
    lock_state()
    profiles = eligible_profiles(user_id=profile.user_id)
    if not profiles or profiles[0].updated_at != profile.updated_at:
        raise CollectionError("profile_changed", "Onboarding changed. Retry with the current profile.")
    now = timezone.now()
    if coverage_count(profile, settings, now) >= settings.minimum:
        return None
    key = requirements_key(profile, settings)
    job = JobRequest.objects.filter(key=key, status__in=ACTIVE).first()
    if job and (existing := job.jobsubscription_set.filter(profile=profile).first()):
        return existing
    cutoff = now - timedelta(hours=24)
    per_user = bounded_int("JOB_SEARCH_USER_LIMIT", 3, 1, 20)
    if JobSubscription.objects.filter(profile=profile, created_at__gte=cutoff).count() >= per_user:
        raise CollectionError("rate_limit", "Daily job search request limit reached.")
    if job is None:
        global_limit = bounded_int("JOB_SEARCH_GLOBAL_LIMIT", 20, 1, 100)
        if JobRequest.objects.filter(Q(created_at__gte=cutoff) | Q(status__in=ACTIVE)).count() >= global_limit:
            raise CollectionError("rate_limit", "Daily job collection capacity reached.")
        job = JobRequest.objects.create(key=key)
    return JobSubscription.objects.create(profile=profile, request=job)


def represent(subscription):
    job = subscription.request
    return {
        "request_id": str(subscription.pk), "status": job.status, "created_at": subscription.created_at,
        "started_at": job.started_at, "finished_at": job.finished_at,
    }


@transaction.atomic
def claim():
    state = lock_state()
    now = timezone.now()
    if state.lease_until and state.lease_until > now:
        return None
    running = JobRequest.objects.filter(status=JobRequest.Status.RUNNING)
    running.filter(started_at__lte=now - LEASE).update(status=JobRequest.Status.FAILED, finished_at=now)
    if running.exists():
        return None
    job = JobRequest.objects.filter(status=JobRequest.Status.PENDING).order_by("created_at", "pk").first()
    if job:
        job.status = JobRequest.Status.RUNNING
        job.started_at = now
        job.save(update_fields=["status", "started_at"])
    return job


def process_next(settings, provider):
    job = claim()
    if job is None:
        return None
    running = JobRequest.objects.filter(pk=job.pk, status=JobRequest.Status.RUNNING)
    try:
        profile_ids = job.jobsubscription_set.values("profile_id")
        candidates = OnboardingProfile.objects.filter(
            pk__in=profile_ids, user__is_active=True, completed=True,
        ).prefetch_related("knowledge")
        profiles = [
            profile for profile in candidates
            if profile.target_job_role in dict(DOMAIN_ROLES.get(profile.career_domain, ()))
            and requirements_key(profile, settings) == job.key
        ]
        now = timezone.now()
        if not profiles:
            running.update(status=JobRequest.Status.FAILED, finished_at=now)
        elif all(coverage_count(profile, settings, now) >= settings.minimum for profile in profiles):
            running.update(status=JobRequest.Status.COMPLETED, finished_at=now)
        else:
            execute(profiles, settings, provider, request=job)
    except CollectionError as error:
        if error.code == "busy":
            running.update(status=JobRequest.Status.PENDING, started_at=None)
            return None
        running.update(status=JobRequest.Status.FAILED, finished_at=timezone.now())
    except BaseException:
        running.update(status=JobRequest.Status.FAILED, finished_at=timezone.now())
        raise
    job.refresh_from_db()
    return job

