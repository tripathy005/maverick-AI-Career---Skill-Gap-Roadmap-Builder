import math
import re
from collections import Counter
from datetime import timedelta
from decimal import ROUND_DOWN, Decimal
from time import monotonic
from uuid import NAMESPACE_URL, uuid4, uuid5

from django.db import transaction
from django.utils import timezone

from apps.onboarding.models import OnboardingProfile
from common.dataset_storage import DatasetStorageError

from .models import (
    CollectionRun, CollectionState, ProfilePublication, ProfileResult, Recommendation, Resource, ResourceSnapshot,
)
from .normalization import Candidate, normalize_result
from .personalization import plan_for
from .provider import BATCH_SIZE, CollectionError, query_key

LEASE_DURATION = timedelta(minutes=30)
COLLECTION_SECONDS = 600
MAX_PROFILES = 100
SCHEMA_VERSION = 1
METADATA_FIELDS = (
    "title", "description", "format", "difficulty", "pricing", "certification_related",
    "project_based", "channel", "availability", "collected_at",
)


def eligible_profiles(user_id=None):
    profiles = OnboardingProfile.objects.filter(completed=True, user__is_active=True)
    if user_id is not None:
        profiles = profiles.filter(user_id=user_id)
    profiles = list(profiles.order_by("pk").prefetch_related("knowledge")[:MAX_PROFILES + 1])
    if not profiles:
        raise CollectionError("no_profiles", "No eligible completed onboarding profiles.")
    if len(profiles) > MAX_PROFILES:
        raise CollectionError("profile_limit", "Eligible profiles exceed the manual collector limit.")
    return profiles


def query_terms(plans, field):
    return list(dict.fromkeys(search.term for plan in plans.values() for search in getattr(plan, field)))


def check_plan_budget(plans, config):
    initial = query_terms(plans, "initial")
    first_terms = set(initial)
    fallback = [term for term in query_terms(plans, "fallback") if term not in first_terms]
    if len(initial) + len(fallback) > config.max_queries:
        raise CollectionError("query_limit", "Planned queries exceed LEARNING_RESOURCE_MAX_QUERIES.")
    batches = math.ceil(len(initial) / BATCH_SIZE) + math.ceil(len(fallback) / BATCH_SIZE)
    charge = (config.max_charge / max(1, batches)).quantize(Decimal("0.0001"), rounding=ROUND_DOWN)
    if charge <= 0:
        raise CollectionError("configuration", "The Apify budget is too small for the planned batches.")
    return charge


@transaction.atomic
def start_run(isolated):
    CollectionState.objects.get_or_create()
    state = CollectionState.objects.select_for_update().get()
    now = timezone.now()
    if state.lease_until and state.lease_until > now:
        raise CollectionError("busy", "A learning resource collection is already running.")
    if state.lease_owner:
        CollectionRun.objects.filter(pk=state.lease_owner, status=CollectionRun.Status.COLLECTING).update(
            status=CollectionRun.Status.FAILED, failure_code="interrupted", finished_at=now,
        )
    run = CollectionRun.objects.create(isolated=isolated)
    state.lease_owner = run.pk
    state.lease_until = now + LEASE_DURATION
    state.save(update_fields=["lease_owner", "lease_until"])
    return run


def check_deadline(deadline):
    if monotonic() >= deadline:
        raise CollectionError("timeout", "Collection exceeded its execution deadline.")


def fetch_queries(provider, cache, terms, charge):
    pending = [term for term in terms if query_key(term) not in cache]
    for offset in range(0, len(pending), BATCH_SIZE):
        cache.update(provider.collect(pending[offset:offset + BATCH_SIZE], charge))


def previous_candidates(profiles):
    old = {}
    active = ProfilePublication.objects.filter(profile__in=profiles).values_list("profile_id", "result_id")
    profiles_by_result = {result_id: profile_id for profile_id, result_id in active}
    rows = Recommendation.objects.filter(result_id__in=profiles_by_result).select_related("snapshot__resource")
    for row in rows:
        resource = row.snapshot.resource
        metadata = {field: row.snapshot.metadata[field] for field in METADATA_FIELDS}
        old.setdefault(profiles_by_result[row.result_id], []).append(
            Candidate(resource.kind, resource.platform, resource.external_id, resource.url, metadata)
        )
    return old


def rank_candidates(plan, candidates, kind):
    eligible = []
    role = plan.role.casefold()
    for candidate in candidates.values():
        if candidate.kind != kind:
            continue
        metadata = candidate.metadata
        title = metadata["title"].casefold()
        text = f"{title} {metadata['description'] or ''}".casefold()
        matches = [
            skill for skill in plan.skills
            if re.search(rf"(?<![\w+#]){re.escape(skill.casefold())}(?![\w+#])", text)
        ]
        if not matches:
            continue
        matches.sort(key=lambda skill: (
            skill.casefold() not in title,
            metadata["difficulty"] != plan.skills[skill],
            list(plan.skills).index(skill),
        ))
        level = metadata["difficulty"]
        if level == "advanced" and all(plan.skills[skill] == "beginner" for skill in matches):
            continue
        score = (
            level == plan.skills[matches[0]], matches[0].casefold() in title,
            role in text, metadata["collected_at"], len(matches),
        )
        eligible.append((score, candidate, matches))
    eligible.sort(key=lambda item: (item[0], item[1].url), reverse=True)
    groups = Counter()
    ordered = []
    while eligible:
        index = min(range(len(eligible)), key=lambda index: groups[eligible[index][2][0]])
        _, candidate, matches = eligible.pop(index)
        groups[matches[0]] += 1
        ordered.append((candidate, matches))
    return ordered


def select_for_profile(plan, cache, searches, previous, config, collected_at, normalized):
    candidates = {}
    for search in searches:
        key = query_key(search.term)
        if key not in normalized:
            normalized[key] = [
                item for raw in cache.get(key, ())
                if (item := normalize_result(raw, search.kind, collected_at)) is not None
            ]
        for item in normalized[key]:
            candidates.setdefault(item.url, item)
    for item in previous:
        candidates.setdefault(item.url, item)
    videos = rank_candidates(plan, candidates, "video")
    courses = rank_candidates(plan, candidates, "course")
    individual = [entry for entry in videos if entry[0].metadata["format"] != "playlist"]
    playlists = [entry for entry in videos if entry[0].metadata["format"] == "playlist"]
    return {
        "videos": individual[:max(config.min_videos, 10)] + playlists[:3],
        "courses": courses[:max(config.min_courses, 10)],
    }


def coverage(selections, config):
    video_count = sum(candidate.metadata["format"] != "playlist" for candidate, _ in selections["videos"])
    course_count = len(selections["courses"])
    return video_count, course_count, video_count < config.min_videos or course_count < config.min_courses


def collect_recommendations(profiles, plans, config, provider, charge):
    cache = {}
    normalized = {}
    started = timezone.now().isoformat()
    fetch_queries(provider, cache, query_terms(plans, "initial"), charge)
    selections = {
        pk: select_for_profile(plan, cache, plan.initial, (), config, started, normalized)
        for pk, plan in plans.items()
    }
    lacking = {pk: plans[pk] for pk, selection in selections.items() if coverage(selection, config)[2]}
    if lacking:
        fetch_queries(provider, cache, query_terms(lacking, "fallback"), charge)
        previous = previous_candidates([profile for profile in profiles if profile.pk in lacking])
        for pk, plan in lacking.items():
            selections[pk] = select_for_profile(
                plan, cache, (*plan.initial, *plan.fallback), previous.get(pk, ()), config, started, normalized,
            )
    return selections


def resource_id(candidate):
    return uuid5(NAMESPACE_URL, f"maverick:{candidate.platform}:{candidate.external_id}")


def dataset_documents(run, results, selections):
    resources = {"videos": {}, "courses": {}}
    documents = {}
    profile_coverage = []
    for result in results:
        for collection, entries in selections[result.profile_id].items():
            associations = []
            for rank, (candidate, skills) in enumerate(entries, 1):
                identity = str(resource_id(candidate))
                resources[collection].setdefault(identity, {
                    "id": identity, "type": candidate.kind, "platform": candidate.platform,
                    "external_id": candidate.external_id, "url": candidate.url, **candidate.metadata,
                })
                associations.append({"id": identity, "rank": rank, "matched_skills": skills})
            documents[f"recommendations/{result.reference}/{collection}.json"] = associations
        profile_coverage.append({
            "reference": str(result.reference),
            "individual_video_count": result.video_count,
            "course_count": result.course_count,
        })
    for collection, values in resources.items():
        documents[f"resources/{collection}.json"] = list(values.values())
    manifest = {
        "schema_version": SCHEMA_VERSION, "dataset_version": str(run.pk),
        "started_at": run.started_at.isoformat(), "validated_at": timezone.now().isoformat(),
        "profile_count": len(results), "video_count": len(resources["videos"]), "course_count": len(resources["courses"]),
        "coverage": profile_coverage, "validation": "complete",
    }
    return documents, manifest


def upload_dataset(storage, run, results, selections, deadline):
    documents, manifest = dataset_documents(run, results, selections)
    checksums = {}
    try:
        for path, document in documents.items():
            check_deadline(deadline)
            checksum = storage.put_json(run.pk, path, document)
            checksums[storage.object_key(run.pk, path)] = checksum
            if storage.get_verified_json(run.pk, path, checksum) != document:
                raise CollectionError("storage_integrity", "Dataset object integrity verification failed.")
        manifest["objects"] = checksums
        check_deadline(deadline)
        checksum = storage.put_json(run.pk, "manifest.json", manifest)
        if storage.get_verified_json(run.pk, "manifest.json", checksum) != manifest:
            raise CollectionError("storage_integrity", "Dataset manifest integrity verification failed.")
    except DatasetStorageError:
        raise CollectionError("storage", "Staged S3 upload or verification failed.") from None
    return checksum


def persist_recommendations(run, results, selections):
    snapshots = {}
    edges = []
    for result in results:
        rank = 0
        for entries in selections[result.profile_id].values():
            for candidate, skills in entries:
                identity = resource_id(candidate)
                if identity not in snapshots:
                    resource, _ = Resource.objects.get_or_create(pk=identity, defaults={
                        "kind": candidate.kind, "platform": candidate.platform,
                        "external_id": candidate.external_id, "url": candidate.url,
                    })
                    snapshots[identity] = ResourceSnapshot.objects.create(run=run, resource=resource, metadata=candidate.metadata)
                rank += 1
                edges.append(Recommendation(result=result, snapshot=snapshots[identity], rank=rank, matched_skills=skills))
    Recommendation.objects.bulk_create(edges, batch_size=500)


@transaction.atomic
def publish(run, results, selections, checksum, deadline):
    state = CollectionState.objects.select_for_update().get()
    check_deadline(deadline)
    if state.lease_owner != run.pk or state.lease_until <= timezone.now():
        raise CollectionError("lease_lost", "The collection no longer owns the publication lease.")
    expected = {result.profile_id: result.profile_updated_at for result in results}
    profiles = OnboardingProfile.objects.select_related("user").select_for_update(no_key=True, of=("self", "user"))
    current = {
        profile.pk: profile.updated_at
        for profile in profiles.filter(pk__in=expected, user__is_active=True, completed=True).order_by("pk")
    }
    if current != expected:
        raise CollectionError("profile_changed", "An eligible profile changed during collection.")
    persist_recommendations(run, results, selections)
    for result in results:
        ProfilePublication.objects.update_or_create(profile_id=result.profile_id, defaults={"result": result})
    run.status = CollectionRun.Status.PUBLISHED
    run.finished_at = timezone.now()
    run.manifest_checksum = checksum
    run.save(update_fields=["status", "finished_at", "manifest_checksum"])
    if not run.isolated:
        state.active_run = run
        state.save(update_fields=["active_run"])


def execute_collection(profiles, config, storage, provider_class, *, isolated=False):
    plans = {profile.pk: plan_for(profile) for profile in profiles}
    charge = check_plan_budget(plans, config)
    run = start_run(isolated)
    deadline = monotonic() + COLLECTION_SECONDS
    try:
        results = ProfileResult.objects.bulk_create([
            ProfileResult(run=run, profile=profile, profile_updated_at=profile.updated_at, reference=uuid4())
            for profile in profiles
        ])
        selections = collect_recommendations(profiles, plans, config, provider_class(config, deadline), charge)
        for result in results:
            result.video_count, result.course_count, result.insufficient = coverage(selections[result.profile_id], config)
        ProfileResult.objects.bulk_update(results, ["video_count", "course_count", "insufficient"])
        if any(result.insufficient for result in results):
            raise CollectionError("coverage", "Some profiles lacked enough relevant individual videos or courses.")
        checksum = upload_dataset(storage, run, results, selections, deadline)
        publish(run, results, selections, checksum, deadline)
    except BaseException as error:
        code = error.code if isinstance(error, CollectionError) else "interrupted" if isinstance(error, KeyboardInterrupt) else "internal"
        CollectionRun.objects.filter(pk=run.pk, status=CollectionRun.Status.COLLECTING).update(
            status=CollectionRun.Status.INCOMPLETE if code == "coverage" else CollectionRun.Status.FAILED,
            failure_code=code, finished_at=timezone.now(),
        )
        raise
    finally:
        CollectionState.objects.filter(lease_owner=run.pk).update(lease_owner=None, lease_until=None)
    return run
