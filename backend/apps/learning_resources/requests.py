import hashlib
import json
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.onboarding.models import OnboardingProfile

from .collection import LEASE_DURATION, coverage, execute_collection, pool_candidates, select_for_profile
from .models import CollectionRequest, CollectionState, SearchSubscription
from .personalization import plan_for
from .provider import CollectionError, bounded_int

ACTIVE = (CollectionRequest.Status.PENDING, CollectionRequest.Status.RUNNING)
WINDOW = timedelta(hours=24)


def requirements_key(profile, plan):
    requirements = [
        profile.career_domain, profile.target_job_role, sorted(plan.skills.items()),
        [search.term for search in (*plan.initial, *plan.fallback)],
    ]
    return hashlib.sha256(json.dumps(requirements).encode()).hexdigest()


def pool_selection(profile, plan, targets):
    return select_for_profile(plan, pool_candidates(profile, plan), targets)


def state_lock():
    CollectionState.objects.get_or_create()
    return CollectionState.objects.select_for_update().get()


@transaction.atomic
def subscribe(profile, plan, targets):
    state_lock()
    profile = OnboardingProfile.objects.filter(
        pk=profile.pk, updated_at=profile.updated_at, completed=True, user__is_active=True,
    ).first()
    if profile is None:
        raise CollectionError("profile_changed", "Onboarding changed. Retry with the current profile.")
    if not coverage(pool_selection(profile, plan, targets), targets)[2]:
        return None
    key = requirements_key(profile, plan)
    job = CollectionRequest.objects.filter(requirements_key=key, status__in=ACTIVE).first()
    if job:
        existing = SearchSubscription.objects.filter(profile=profile, request=job).first()
        if existing:
            return existing
    cutoff = timezone.now() - WINDOW
    per_user = bounded_int("LEARNING_RESOURCE_SEARCH_USER_LIMIT", 3, 1, 20)
    global_limit = bounded_int("LEARNING_RESOURCE_SEARCH_GLOBAL_LIMIT", 20, 1, 100)
    if SearchSubscription.objects.filter(profile=profile, created_at__gte=cutoff).count() >= per_user:
        raise CollectionError("rate_limit", "Daily search request limit reached.")
    if job is None:
        if CollectionRequest.objects.filter(Q(created_at__gte=cutoff) | Q(status__in=ACTIVE)).count() >= global_limit:
            raise CollectionError("rate_limit", "Daily collection request capacity reached.")
        job = CollectionRequest.objects.create(requirements_key=key)
    return SearchSubscription.objects.create(profile=profile, request=job)


def latest_subscription(profile, plan):
    return SearchSubscription.objects.filter(
        profile=profile, request__requirements_key=requirements_key(profile, plan),
    ).select_related("request").order_by("-created_at", "-pk").first()


def request_status(subscription):
    job = subscription.request
    return {
        "request_id": str(subscription.pk), "status": job.status, "created_at": subscription.created_at,
        "started_at": job.started_at, "finished_at": job.finished_at,
    }


def subscribers(job):
    profiles = OnboardingProfile.objects.filter(
        searchsubscription__request=job, completed=True, user__is_active=True,
    ).order_by("pk").prefetch_related("knowledge")
    return [(profile, plan) for profile in profiles if requirements_key(profile, plan := plan_for(profile)) == job.requirements_key]


@transaction.atomic
def claim_next():
    state = state_lock()
    now = timezone.now()
    if state.lease_until and state.lease_until > now:
        return None
    running = CollectionRequest.objects.filter(status=CollectionRequest.Status.RUNNING)
    running.filter(started_at__lt=now - LEASE_DURATION).update(
        status=CollectionRequest.Status.FAILED, finished_at=now,
    )
    if running.exists():
        return None
    job = CollectionRequest.objects.filter(status=CollectionRequest.Status.PENDING).order_by("created_at", "pk").first()
    if job:
        job.status = CollectionRequest.Status.RUNNING
        job.started_at = now
        job.save(update_fields=["status", "started_at"])
    return job


def finish(job, status):
    CollectionRequest.objects.filter(pk=job.pk, status=CollectionRequest.Status.RUNNING).update(
        status=status, finished_at=timezone.now(),
    )


def process_next(config, storage, provider):
    job = claim_next()
    if job is None:
        return None
    try:
        profiles = subscribers(job)
        status = CollectionRequest.Status.FAILED
        if profiles:
            if any(coverage(pool_selection(profile, plan, config), config)[2] for profile, plan in profiles):
                execute_collection(
                    [profile for profile, _ in profiles], config, storage, provider, isolated=True, request_id=job.pk,
                )
            status = CollectionRequest.Status.COMPLETED
    except CollectionError as error:
        if error.code == "busy":
            CollectionRequest.objects.filter(pk=job.pk, status=CollectionRequest.Status.RUNNING).update(
                status=CollectionRequest.Status.PENDING, started_at=None,
            )
            return None
        status = CollectionRequest.Status.INSUFFICIENT if error.code == "coverage" else CollectionRequest.Status.FAILED
    except BaseException:
        finish(job, CollectionRequest.Status.FAILED)
        raise
    finish(job, status)
    job.refresh_from_db()
    return job


@transaction.atomic
def settle_covered_requests(targets):
    state_lock()
    pending = CollectionRequest.objects.filter(status=CollectionRequest.Status.PENDING).order_by("created_at")[:100]
    now = timezone.now()
    for job in pending:
        profiles = subscribers(job)
        if profiles and all(not coverage(pool_selection(profile, plan, targets), targets)[2] for profile, plan in profiles):
            job.status = CollectionRequest.Status.COMPLETED
            job.finished_at = now
            job.save(update_fields=["status", "finished_at"])
