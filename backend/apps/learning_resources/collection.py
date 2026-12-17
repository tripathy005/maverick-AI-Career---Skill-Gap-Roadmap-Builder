import logging
import math
import re
from collections import deque
from datetime import timedelta
from decimal import ROUND_DOWN, Decimal
from heapq import heapify, heappop, heappush
from itertools import zip_longest
from time import monotonic
from uuid import NAMESPACE_URL, uuid4, uuid5

from django.db import DatabaseError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.onboarding.models import OnboardingProfile
from common.dataset_storage import DatasetStorageError

from .models import (
    CollectedQuery, CollectionRequest, CollectionRun, CollectionState, ProfilePublication, ProfileResult,
    Recommendation, Resource, ResourceSnapshot, RoleResource, SkillResource,
)
from .normalization import Candidate, bounded_record, normalize_result
from .personalization import plan_for
from .provider import BATCH_SIZE, CollectionError, bounded_int, query_key

logger = logging.getLogger("maverick.learning")

LEASE_DURATION = timedelta(minutes=30)
COLLECTION_SECONDS = 1500  # at most 30 queries in batches of 10; must stay below LEASE_DURATION
SCHEMA_VERSION = 1
RAW_RETENTION = timedelta(days=30)


def eligible_profiles(user_id=None, career_domain=None, job_role=None):
    profiles = OnboardingProfile.objects.filter(completed=True, user__is_active=True)
    if user_id is not None:
        profiles = profiles.filter(user_id=user_id)
    if career_domain and job_role:
        profiles = profiles.filter(career_domain=career_domain, target_job_role=job_role)
    profiles = list(profiles.order_by("pk").prefetch_related("knowledge"))
    if not profiles:
        raise CollectionError("no_profiles", "No eligible completed onboarding profiles.")
    return profiles


def query_terms(plans, field):
    groups = dict.fromkeys(getattr(plan, field) for plan in plans.values())
    return list(dict.fromkeys(search.term for layer in zip_longest(*groups) for search in layer if search is not None))


def check_plan_budget(plans, config):
    initial = query_terms(plans, "initial")
    first_terms = set(initial)
    fallback = [term for term in query_terms(plans, "fallback") if term not in first_terms]
    initial_count = min(len(initial), config.max_queries)
    fallback_count = min(len(fallback), config.max_queries - initial_count)
    # Reserve a separate batch for supplemental searches if they fit the query budget.
    batches = math.ceil(initial_count / BATCH_SIZE) + math.ceil(fallback_count / BATCH_SIZE)
    charge = (config.max_charge / max(1, batches)).quantize(Decimal("0.0001"), rounding=ROUND_DOWN)
    if charge <= 0:
        raise CollectionError("configuration", "The Apify budget is too small for the planned batches.")
    return charge


@transaction.atomic
def start_run(isolated, *, storage_mode="s3", source_provider=""):
    CollectionState.objects.get_or_create()
    state = CollectionState.objects.select_for_update().get()
    now = timezone.now()
    if state.lease_until and state.lease_until > now:
        raise CollectionError("busy", "A learning resource collection is already running.")
    if state.lease_owner:
        CollectionRun.objects.filter(pk=state.lease_owner, status=CollectionRun.Status.COLLECTING).update(
            status=CollectionRun.Status.FAILED, failure_code="interrupted", finished_at=now,
        )
    run = CollectionRun.objects.create(
        isolated=isolated, storage_mode=storage_mode, source_provider=source_provider,
    )
    state.lease_owner = run.pk
    state.lease_until = now + LEASE_DURATION
    state.save(update_fields=["lease_owner", "lease_until"])
    return run


def check_deadline(deadline):
    if monotonic() >= deadline:
        raise CollectionError("timeout", "Collection exceeded its execution deadline.")


QUERY_PRICE_USD = Decimal("0.0045")  # Google search scraper, per results page (free tier, Dec 2026)


def due_queries(terms):
    """The queries a collection would pay for now: not paid for within the reuse window."""
    recent = recently_collected(terms)
    return [term for term in terms if query_key(term) not in recent]


def query_reuse_hours():
    """How long a paid Google query is reused instead of re-run (0 disables reuse)."""
    return bounded_int("LEARNING_QUERY_REUSE_HOURS", 240, 0, 2160)


def recently_collected(terms):
    hours = query_reuse_hours()
    if not hours or not terms:
        return set()
    return set(CollectedQuery.objects.filter(
        key__in=[query_key(term) for term in terms], collected_at__gte=timezone.now() - timedelta(hours=hours),
    ).values_list("key", flat=True))


def record_collected(keys):
    """Remember paid queries, but only after their results were published.

    Best effort: the collection is already published, so a failure here only means those queries
    may be paid for again by the next run.
    """
    now = timezone.now()
    try:
        CollectedQuery.objects.bulk_create(
            [CollectedQuery(key=key, collected_at=now) for key in keys],
            update_conflicts=True, unique_fields=["key"], update_fields=["collected_at"],
        )
    except DatabaseError:
        logger.warning("Collected queries could not be recorded.")


def fetch_queries(provider, cache, terms, charge, limit):
    """Fetch the queries not already in `cache` or paid for recently, at most `limit` per collection.

    A batch the Actor fails to finish is skipped: its queries stay uncached (and unrecorded) so a later
    run retries them. Only when every batch fails and nothing was collected does the run fail.
    """
    recent = recently_collected(terms)
    pending = [term for term in terms if query_key(term) not in cache and query_key(term) not in recent]
    pending = pending[:max(0, limit - len(cache))]
    attempted = failed = 0
    last_error = None
    for offset in range(0, len(pending), BATCH_SIZE):
        batch = pending[offset:offset + BATCH_SIZE]
        attempted += 1
        try:
            results = provider.collect(batch, charge)
        except CollectionError as error:
            if error.code != "actor_failed":
                raise
            failed, last_error = failed + 1, error
            logger.warning("A learning-resource batch did not finish and was skipped.")
            continue
        cache.update({query_key(term): results.get(query_key(term), []) for term in batch})
    if attempted and failed == attempted and not any(cache.values()):
        raise last_error


def snapshot_candidate(snapshot):
    resource = snapshot.resource
    return Candidate(
        resource.kind, resource.platform, resource.external_id, resource.url,
        snapshot.metadata,
    )


def pool_snapshots(profile, plan):
    return ResourceSnapshot.objects.filter(
        latest_pool_resources__role_links__career_domain=profile.career_domain,
        latest_pool_resources__role_links__job_role=profile.target_job_role,
        latest_pool_resources__skill_links__skill__in=plan.skills,
    ).select_related("resource", "run").defer("provider_metadata", "run__raw_results").distinct()


def pool_candidates(profile, plan):
    return [snapshot_candidate(snapshot) for snapshot in pool_snapshots(profile, plan)]


def matching_skills(plan, candidate):
    metadata = candidate.metadata
    text = f"{metadata['title']} {metadata['description'] or ''}".casefold()
    return [
        skill for skill in plan.skills
        if re.search(rf"(?<![\w+#]){re.escape(skill.casefold())}(?![\w+#])", text)
    ]


def rank_candidates(plan, candidates, kind):
    eligible = []
    role = plan.role.casefold()
    skill_order = {skill: index for index, skill in enumerate(plan.skills)}
    for candidate in candidates.values():
        if candidate.kind != kind or candidate.metadata.get("availability") == "unavailable":
            continue
        metadata = candidate.metadata
        title = metadata["title"].casefold()
        matches = matching_skills(plan, candidate)
        if not matches:
            continue
        matches.sort(key=lambda skill: (
            skill.casefold() not in title,
            metadata["difficulty"] != plan.skills[skill],
            skill_order[skill],
        ))
        level = metadata["difficulty"]
        if level == "advanced" and all(plan.skills[skill] == "beginner" for skill in matches):
            continue
        score = (
            level == plan.skills[matches[0]], matches[0].casefold() in title,
            role in f"{title} {metadata['description'] or ''}".casefold(),
            plan.prefer_projects and (bool(metadata.get("project_based")) or metadata["format"] == "practical"),
            plan.short_preparation and bool(re.search(r"\b(quick|short|crash course)\b", title)),
            metadata["collected_at"], len(matches),
        )
        eligible.append((score, candidate, matches))
    eligible.sort(key=lambda item: (item[0], item[1].url), reverse=True)
    groups = {}
    for index, (_, candidate, matches) in enumerate(eligible):
        groups.setdefault(matches[0], deque()).append((index, candidate, matches))
    heap = [(0, group[0][0], skill) for skill, group in groups.items()]
    heapify(heap)
    ordered = []
    while heap:
        count, _, skill = heappop(heap)
        group = groups[skill]
        _, candidate, matches = group.popleft()
        ordered.append((candidate, matches))
        if group:
            heappush(heap, (count + 1, group[0][0], skill))
    return ordered


def mix_free_and_paid(courses):
    """Alternate free and other (paid/unknown) courses, each group in its own rank order, so the
    Learning Hub always shows both categories when both were collected."""
    free = [entry for entry in courses if entry[0].metadata.get("pricing") == "free"]
    others = [entry for entry in courses if entry[0].metadata.get("pricing") != "free"]
    mixed = []
    for index in range(max(len(free), len(others))):
        mixed.extend(group[index] for group in (others, free) if index < len(group))
    return mixed


def select_for_profile(plan, candidates, config):
    candidates = {candidate.url: candidate for candidate in candidates}
    videos = rank_candidates(plan, candidates, "video")
    courses = mix_free_and_paid(rank_candidates(plan, candidates, "course"))
    individual = [entry for entry in videos if entry[0].metadata["format"] != "playlist"]
    playlists = [entry for entry in videos if entry[0].metadata["format"] == "playlist"]
    return {
        "videos": individual[:max(config.min_videos, 10)] + playlists[:5],
        "courses": courses[:max(config.min_courses, 10)],
    }


def coverage(selections, config):
    video_count = sum(candidate.metadata["format"] != "playlist" for candidate, _ in selections["videos"])
    course_count = len(selections["courses"])
    return video_count, course_count, video_count < config.min_videos or course_count < config.min_courses


def collect_recommendations(profiles, plans, config, provider, charge):
    cache = {}
    normalized = {}
    pools = {}
    started = timezone.now().isoformat()
    provider_name = getattr(provider, "identifier_name", "custom")

    def fresh_candidates(plan):
        candidates = {}
        for search in (*plan.initial, *plan.fallback):
            key = query_key(search.term)
            if key not in cache:
                continue
            if key not in normalized:
                normalized[key] = [
                    item for raw in cache[key]
                    if (item := normalize_result(raw, search.kind, started, query=search.term, provider=provider_name))
                    is not None
                ]
            for item in normalized[key]:
                candidates.setdefault(item.url, item)
        return candidates

    def map_candidates():
        mappings = {}
        by_role = {}
        seen = set()
        for profile in profiles:
            plan = plans[profile.pk]
            role = (profile.career_domain, profile.target_job_role)
            group = (role, plan.initial, plan.fallback, frozenset(plan.skills))
            if group in seen:
                continue
            seen.add(group)
            for candidate in fresh_candidates(plan).values():
                skills = matching_skills(plan, candidate)
                if skills:
                    item = mappings.setdefault(candidate.url, (candidate, set(), set()))
                    item[1].add(role)
                    item[2].update(skills)
                    by_role.setdefault(role, {})[candidate.url] = item[0]
        return mappings, by_role

    def select_profiles(by_role):
        selections = {}
        for profile in profiles:
            role = (profile.career_domain, profile.target_job_role)
            plan = plans[profile.pk]
            pool_key = (*role, frozenset(plan.skills))
            if pool_key not in pools:
                pools[pool_key] = pool_candidates(profile, plan)
            shared = by_role.get(role, {})
            previous = [item for item in pools[pool_key] if item.url not in shared]
            selections[profile.pk] = select_for_profile(plan, [*previous, *shared.values()], config)
        return selections

    fetch_queries(provider, cache, query_terms(plans, "initial"), charge, config.max_queries)
    mappings, by_role = map_candidates()
    selections = select_profiles(by_role)
    lacking = {pk: plans[pk] for pk, selection in selections.items() if coverage(selection, config)[2]}
    if lacking:
        fetch_queries(provider, cache, query_terms(lacking, "fallback"), charge, config.max_queries)
        mappings, by_role = map_candidates()
        selections = select_profiles(by_role)
    # The audit sample is bounded independently of the provider response and accepted resource metadata.
    audit = {}
    remaining = 100
    for term, records in cache.items():
        if not remaining:
            break
        sample = [bounded_record(raw) for raw in records[:min(3, remaining)]]
        if sample:
            audit[term] = sample
            remaining -= len(sample)
    return selections, mappings, audit, list(cache)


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


def persist_pool(run, mappings, *, activate=True):
    snapshots = {}
    role_links = []
    skill_links = []
    for candidate, roles, skills in mappings.values():
        collected_at = parse_datetime(candidate.metadata["collected_at"])
        resource, _ = Resource.objects.get_or_create(platform=candidate.platform, external_id=candidate.external_id, defaults={
            "id": resource_id(candidate), "kind": candidate.kind, "url": candidate.url,
            "first_collected_at": collected_at,
        })
        metadata = candidate.metadata
        snapshot = ResourceSnapshot.objects.create(
            run=run, resource=resource, metadata=metadata, provider_metadata=candidate.provider_metadata,
            title=metadata["title"], description=metadata["description"], content_format=metadata["format"],
            difficulty=metadata["difficulty"], pricing=metadata["pricing"], availability=metadata["availability"],
            original_url=metadata["original_url"], search_query=metadata["search_query"],
            search_position=metadata["search_position"],
        )
        if not activate:
            continue
        resource.latest_snapshot = snapshot
        resource.first_collected_at = resource.first_collected_at or collected_at
        resource.last_collected_at = collected_at
        resource.save(update_fields=["latest_snapshot", "first_collected_at", "last_collected_at"])
        snapshots[candidate.url] = snapshot
        role_links.extend(RoleResource(resource=resource, career_domain=domain, job_role=role) for domain, role in roles)
        skill_links.extend(SkillResource(resource=resource, skill=skill) for skill in skills)
    RoleResource.objects.bulk_create(role_links, ignore_conflicts=True, batch_size=500)
    SkillResource.objects.bulk_create(skill_links, ignore_conflicts=True, batch_size=500)
    return snapshots


def persist_recommendations(results, selections, snapshots):
    edges = []
    for result in results:
        rank = 0
        for entries in selections[result.profile_id].values():
            for candidate, skills in entries:
                if candidate.url not in snapshots:
                    snapshots[candidate.url] = Resource.objects.get(url=candidate.url).latest_snapshot
                rank += 1
                edges.append(Recommendation(
                    result=result, snapshot=snapshots[candidate.url], rank=rank, matched_skills=skills,
                ))
    Recommendation.objects.bulk_create(edges, batch_size=500)


@transaction.atomic
def publish(run, results, selections, mappings, checksum, deadline, request_id):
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
    persist_recommendations(results, selections, persist_pool(run, mappings))
    for result in results:
        current_publication = ProfilePublication.objects.filter(
            profile_id=result.profile_id, result__insufficient=False,
            result__career_domain=result.career_domain, result__job_role=result.job_role,
        ).exists()
        if not result.insufficient or not current_publication:
            ProfilePublication.objects.update_or_create(profile_id=result.profile_id, defaults={"result": result})
    run.status = CollectionRun.Status.PUBLISHED
    run.finished_at = timezone.now()
    run.manifest_checksum = checksum
    run.save(update_fields=["status", "finished_at", "manifest_checksum"])
    if request_id:
        updated = CollectionRequest.objects.filter(pk=request_id, status=CollectionRequest.Status.RUNNING).update(
            status=CollectionRequest.Status.INSUFFICIENT if any(result.insufficient for result in results)
            else CollectionRequest.Status.COMPLETED,
            finished_at=run.finished_at,
        )
        if not updated:
            raise CollectionError("request_changed", "The collection request is no longer running.")
    if not run.isolated:
        state.active_run = run
        state.save(update_fields=["active_run"])


def execute_collection(profiles, config, storage, provider_class, *, isolated=False, request_id=None):
    plans = {profile.pk: plan_for(profile) for profile in profiles}
    charge = check_plan_budget(plans, config)
    run = start_run(
        isolated, storage_mode="s3" if storage is not None else "database",
        source_provider=getattr(provider_class, "identifier_name", "custom"),
    )
    deadline = monotonic() + COLLECTION_SECONDS
    try:
        results = ProfileResult.objects.bulk_create([
            ProfileResult(
                run=run, profile=profile, profile_updated_at=profile.updated_at, reference=uuid4(),
                career_domain=profile.career_domain, job_role=profile.target_job_role,
            )
            for profile in profiles
        ])
        selections, mappings, audit, fetched = collect_recommendations(
            profiles, plans, config, provider_class(config, deadline), charge,
        )
        for result in results:
            result.video_count, result.course_count, result.insufficient = coverage(selections[result.profile_id], config)
        ProfileResult.objects.bulk_update(results, ["video_count", "course_count", "insufficient"])
        cutoff = timezone.now() - RAW_RETENTION
        CollectionRun.objects.filter(started_at__lt=cutoff).exclude(raw_results={}).update(raw_results={})
        ResourceSnapshot.objects.filter(run__started_at__lt=cutoff).exclude(provider_metadata={}).update(provider_metadata={})
        CollectionRun.objects.filter(pk=run.pk).update(raw_results=audit)
        if storage is not None and any(result.insufficient for result in results):
            with transaction.atomic():
                persist_pool(run, mappings, activate=False)
            raise CollectionError("coverage", "Some profiles lacked enough relevant individual videos or courses.")
        checksum = upload_dataset(storage, run, results, selections, deadline) if storage is not None else ""
        publish(run, results, selections, mappings, checksum, deadline, request_id)
        record_collected(fetched)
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
