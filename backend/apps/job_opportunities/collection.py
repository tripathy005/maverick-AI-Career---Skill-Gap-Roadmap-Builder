import logging
from collections import defaultdict
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from time import monotonic

from django.db import transaction
from django.utils import timezone

from apps.learning_resources.provider import CollectionError, query_key
from apps.onboarding.models import OnboardingProfile

from .models import Job, JobCollectionState, JobIdentity, JobRecommendation, JobRequest, JobRole, JobRun, JobSkill, JobSnapshot
from .normalization import canonical_url, identity_keys, normalized
from .planning import declared_skills, grouped_searches, relevant_title, role_search
from .recommendations import available_jobs, coverage_count, job_match, ranked

LEASE = timedelta(minutes=15)
RAW_RETENTION = timedelta(days=30)
BASE_SHARE = Decimal("0.75")  # share of the charge ceiling for role searches; the rest is for supplemental ones
SUPPLEMENT_MIN_SECONDS = 90  # skip the optional supplemental pass when less time than this is left

logger = logging.getLogger("maverick.jobs")


def lock_state():
    JobCollectionState.objects.get_or_create(pk=1)
    return JobCollectionState.objects.select_for_update().get(pk=1)


@transaction.atomic
def start_run(provider):
    state = lock_state()
    now = timezone.now()
    if state.lease_until and state.lease_until > now:
        raise CollectionError("busy", "A job collection is already running.")
    if state.run_id:
        JobRun.objects.filter(pk=state.run_id, status="running").update(
            status="failed", failure_code="interrupted", finished_at=now,
        )
    run = JobRun.objects.create(provider=provider)
    state.run, state.lease_until = run, now + LEASE
    state.save(update_fields=["run", "lease_until"])
    return run


def collect_batch(provider, queries, settings, deadline, charge):
    if not queries:
        return []
    result = provider.collect(queries, replace(settings, max_charge=charge), deadline=deadline)
    if monotonic() >= deadline:
        raise CollectionError("timeout", "Job collection exceeded its deadline.")
    if not isinstance(result, dict):
        raise CollectionError("provider_response", "Invalid job provider response.")
    records = []
    for search in queries:
        items = result.get(search)
        if not isinstance(items, list) or len(items) > settings.max_per_role:
            raise CollectionError("provider_response", "Invalid or oversized job results.")
        if items and not any(isinstance(item, dict) and {"title", "company"} <= item.keys() for item in items):
            raise CollectionError("provider_response", "Unexpected job record format.")
        for item in items:
            entry = normalized(item)
            if entry and relevant_title(entry[0]["title"], search.title):
                records.append((search, *entry, identity_keys(provider.identifier, *entry[:2])))
    return records


def needs_supplement(profile, records, settings, now):
    role = role_search(profile)
    skills = declared_skills(profile)
    suitable = set()
    for search, fields, details, _, keys in records:
        if (search.domain, search.role) != (role.domain, role.role) or fields["availability"] == "expired":
            continue
        if fields["application_deadline"] and fields["application_deadline"] <= now:
            continue
        _, match = job_match(profile, skills, details, fields["employment_type"], fields["experience_level"])
        if match["experience_compatibility"] != "outside_reported_range":
            suitable.add(keys[0])
    return len(suitable) < settings.minimum and coverage_count(profile, settings, now) < settings.minimum


def merge_details(previous, incoming):
    merged = {**previous, **{key: value for key, value in incoming.items() if value not in (None, "", "unknown", [])}}
    applications = {canonical_url(item["url"]): item for item in [
        *incoming["application_links"], *previous.get("application_links", []),
    ]}
    merged["application_links"] = list(applications.values())[:20]
    return merged


def persist_record(run, search, fields, details, metadata, keys, now, counts, maximum):
    role = search.domain, search.role
    ids = set(JobIdentity.objects.filter(pk__in=keys).values_list("job_id", flat=True))
    if len(ids) > 1:
        # Conflicting identities require separate source review.
        return None
    job_id = next(iter(ids), None)
    if len(counts[role]) >= maximum and job_id not in counts[role]:
        return None
    if job_id is None:
        job = Job.objects.create(**fields, first_collected_at=now, last_collected_at=now)
    else:
        job = Job.objects.select_related("latest_snapshot").get(pk=job_id)
        if job.latest_snapshot:
            details = merge_details(job.latest_snapshot.details, details)
        for field, value in fields.items():
            if value not in (None, "", "unknown"):
                setattr(job, field, value)
        job.last_collected_at = now
    JobIdentity.objects.bulk_create([JobIdentity(key=key, job=job) for key in keys], ignore_conflicts=True)
    details["listing"] = {field: getattr(job, field) for field in fields}
    for field in ("salary_min", "salary_max", "posted_at", "application_deadline", "last_verified_at"):
        value = details["listing"][field]
        details["listing"][field] = str(value) if value is not None else None
    snapshot, created = JobSnapshot.objects.get_or_create(
        job=job, run=run, defaults={"details": details, "provider_metadata": metadata, "search_queries": [search.term]},
    )
    if not created:
        snapshot.details = details
        # Keep one bounded provider record per vacancy and collection.
        if metadata and not snapshot.provider_metadata:
            snapshot.provider_metadata = metadata
        snapshot.search_queries = list(dict.fromkeys([*snapshot.search_queries, search.term]))
        snapshot.save(update_fields=["details", "provider_metadata", "search_queries"])
    job.latest_snapshot = snapshot
    job.save()
    JobRole.objects.get_or_create(job=job, career_domain=role[0], job_role=role[1])
    skill_requirements = {
        query_key(skill)[:80]: requirement for requirement in ("preferred", "required")
        for skill in details[f"{requirement}_skills"]
    }
    JobSkill.objects.filter(job=job).exclude(skill__in=skill_requirements).delete()
    for skill, requirement in skill_requirements.items():
        JobSkill.objects.update_or_create(job=job, skill=skill, defaults={"requirement": requirement})
    counts[role].add(job.pk)
    return job.pk


@transaction.atomic
def publish(run, profiles, records, query_count, settings, deadline, request):
    state = lock_state()
    now = timezone.now()
    if state.run_id != run.pk or state.lease_until <= now or monotonic() >= deadline:
        raise CollectionError("lease_lost", "Job publication exceeded its collection lease.")
    expected = {profile.pk: profile.updated_at for profile in profiles}
    locked_profiles = OnboardingProfile.objects.filter(
        pk__in=expected, completed=True, user__is_active=True,
    ).select_related("user").order_by("pk").select_for_update(of=("self", "user"))
    actual = {profile.pk: profile.updated_at for profile in locked_profiles}
    if actual != expected:
        raise CollectionError("profile_changed", "An onboarding profile changed during job collection.")
    counts = defaultdict(set)
    ids = set()
    for record in records:
        if (job_id := persist_record(run, *record, now, counts, settings.max_per_role)) is not None:
            ids.add(job_id)
    status = "completed"
    for profile in profiles:
        if coverage_count(profile, settings, now) < settings.minimum:
            status = "insufficient_results"
        selection = ranked(profile, available_jobs(profile, now), settings, now)[:settings.max_per_role]
        if ids:
            JobRecommendation.objects.bulk_create([
                JobRecommendation(
                    profile=profile, run=run, snapshot=job.latest_snapshot, profile_updated_at=profile.updated_at,
                    rank=rank, match=match,
                ) for rank, (job, match) in enumerate(selection, 1)
            ])
    if not ids and not request:
        status = "insufficient_results"
    if request and not JobRequest.objects.filter(pk=request.pk, status=JobRequest.Status.RUNNING).update(
        status=status, finished_at=now,
    ):
        raise CollectionError("request_changed", "Job collection request is no longer running.")
    JobSnapshot.objects.filter(run__started_at__lt=now - RAW_RETENTION).exclude(provider_metadata={}).update(provider_metadata={})
    if monotonic() >= deadline:
        raise CollectionError("timeout", "Job publication exceeded its deadline.")
    run.status, run.finished_at, run.query_count, run.job_count = status, now, query_count, len(ids)
    run.save(update_fields=["status", "finished_at", "query_count", "job_count"])


def execute(profiles, settings, provider, *, request=None):
    run = start_run(provider.identifier)
    deadline = monotonic() + settings.timeout
    try:
        bases, extras = grouped_searches(profiles, settings.max_queries)
        # The role searches get most of the budget; the optional supplemental pass gets the rest.
        base_charge = settings.max_charge * (BASE_SHARE if extras else 1)
        records = collect_batch(provider, bases, settings, deadline, base_charge)
        now = timezone.now()
        lacking = {(profile.career_domain, profile.target_job_role) for profile in profiles
                   if needs_supplement(profile, records, settings, now)}
        extras = [search for search in extras if (search.domain, search.role) in lacking]
        if extras and deadline - monotonic() >= SUPPLEMENT_MIN_SECONDS:
            try:
                records.extend(collect_batch(provider, extras, settings, deadline, settings.max_charge - base_charge))
            except CollectionError as error:
                # Supplemental searches only add variety. Their failure must not discard the role searches.
                logger.warning("Supplemental job searches were skipped.", extra={"error_code": error.code})
                extras = []
        else:
            extras = []
        publish(run, profiles, records, len(bases) + len(extras), settings, deadline, request)
    except BaseException as error:
        code = error.code if isinstance(error, CollectionError) else "internal"
        JobRun.objects.filter(pk=run.pk, status="running").update(
            status="failed", failure_code=code, finished_at=timezone.now(),
        )
        raise
    finally:
        JobCollectionState.objects.filter(run=run).update(run=None, lease_until=None)
    return run

