from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from apps.onboarding.models import OnboardingProfile

from .background import start_collection_in_background
from .collection import coverage, pool_snapshots, select_for_profile, snapshot_candidate
from .models import (
    CollectionRequest,
    CollectionRun,
    ProfilePublication,
    ProfileResult,
    Resource,
    SearchSubscription,
)
from .normalization import COURSE_PATHS
from .personalization import TECHNICAL_TERMS, plan_for
from .provider import CollectionError, CoverageTargets, query_key
from .requests import ACTIVE, latest_subscription, request_status, subscribe
from .serialization import represent_resource
from .student_activity import ACTIONS, apply_action, library, state_fields, states_for

FILTERS = {
    "difficulty": {"beginner", "intermediate", "advanced", "unknown"},
    "pricing": {"free", "paid", "unknown"},
    "platform": {"youtube", *(platform for platform, _ in COURSE_PATHS.values())},
    "resource_type": {"video", "playlist", "one_shot", "course", "certification", "project"},
}


def profile_for(user):
    return OnboardingProfile.objects.filter(user=user, user__is_active=True, completed=True).prefetch_related("knowledge").first()


def onboarding_required(*, http_status=409):
    return Response({"success": False, "status": "onboarding_required", "can_request_search": False}, status=http_status)


def recommendation_rows(profile, plan, targets):
    publication = ProfilePublication.objects.select_related("result__run").defer("result__run__raw_results").filter(
        profile=profile, result__run__status=CollectionRun.Status.PUBLISHED,
        result__career_domain=profile.career_domain, result__job_role=profile.target_job_role,
    ).first()
    snapshots = {snapshot.resource.url: snapshot for snapshot in pool_snapshots(profile, plan)}
    selection = select_for_profile(plan, (snapshot_candidate(snapshot) for snapshot in snapshots.values()), targets)
    video_count, course_count, insufficient = coverage(selection, targets)
    result = publication.result if publication else None
    if (result and result.profile_updated_at == profile.updated_at and not result.insufficient
            and result.video_count >= targets.min_videos and result.course_count >= targets.min_courses):
        rows = [
            (row.snapshot.resource, row.snapshot, row.matched_skills, row.rank)
            for row in result.recommendations.select_related("snapshot__resource").defer("snapshot__provider_metadata")
        ]
        return rows, result.run, False, (result.video_count, result.course_count, False)
    rows = []
    for entries in selection.values():
        for candidate, skills in entries:
            snapshot = snapshots[candidate.url]
            rows.append((snapshot.resource, snapshot, skills, len(rows) + 1))
    run = result.run if result and result.profile_updated_at != profile.updated_at else max(
        (snapshot.run for _, snapshot, _, _ in rows), key=lambda item: item.finished_at, default=None,
    )
    return rows, run, bool(result and result.profile_updated_at != profile.updated_at), (
        video_count, course_count, insufficient,
    )


def matches_filters(item, kind, params, skill):
    if kind and item["type"] != kind:
        return False
    if skill is not None and TECHNICAL_TERMS.get(query_key(skill)) not in item["matched_skills"]:
        return False
    for field in ("difficulty", "pricing", "platform"):
        if field in params and item.get(field) != params[field]:
            return False
    resource_type = params.get("resource_type")
    return resource_type is None or {
        "video": item["type"] == "video" and item["format"] != "playlist",
        "playlist": item["format"] == "playlist",
        "one_shot": item["format"] == "one_shot",
        "course": item["type"] == "course",
        "certification": item.get("certification_related"),
        "project": item.get("project_based"),
    }[resource_type]


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Learning Resources"])
class ResourceView(APIView):
    permission_classes = [IsAuthenticated]


class RecommendationView(ResourceView):
    kind = None

    def get(self, request):
        params = request.query_params
        for name, choices in FILTERS.items():
            if name in params and params[name] not in choices:
                raise ValidationError({name: ["Unsupported filter value."]})
        skill = params.get("skill")
        if skill is not None and (not skill.strip() or len(skill) > 80):
            raise ValidationError({"skill": ["Provide a skill name of up to 80 characters."]})
        profile = profile_for(request.user)
        if profile is None:
            return onboarding_required()
        plan = plan_for(profile)
        targets = CoverageTargets.from_environment()
        rows, run, stale, (video_count, course_count, insufficient) = recommendation_rows(profile, plan, targets)
        subscription = latest_subscription(profile, plan)
        collection_status = request_status(subscription) if subscription else None
        attempted = run or subscription or ProfileResult.objects.filter(
            profile=profile, profile_updated_at=profile.updated_at, insufficient=True,
            run__status=CollectionRun.Status.INCOMPLETE,
        ).exists()
        status = ("insufficient_resources" if attempted else "pending") if insufficient else "available"
        states = states_for(request.user, [resource.pk for resource, _, _, _ in rows])
        items = []
        for row in rows:
            item = {**represent_resource(*row), **state_fields(states.get(row[0].pk))}
            if matches_filters(item, self.kind, params, skill):
                items.append(item)
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(items, request, view=self)
        response = paginator.get_paginated_response(page)
        response.data.update({
            "success": True, "status": status, "dataset_version": str(run.pk) if run else None,
            "last_successful_refresh": run.finished_at if run else None, "stale": stale,
            "career_domain": profile.career_domain, "job_role": profile.target_job_role,
            "video_count": video_count, "course_count": course_count,
            "minimum_videos": targets.min_videos, "minimum_courses": targets.min_courses,
            "can_request_search": insufficient and (not subscription or subscription.request.status not in ACTIVE),
            "collection_status": collection_status,
        })
        return response


class SearchView(ResourceView):
    def post(self, request):
        if request.data != {}:
            raise ValidationError({"detail": "Use an empty JSON object."})
        profile = profile_for(request.user)
        if profile is None:
            return onboarding_required()
        try:
            subscription = subscribe(profile, plan_for(profile), CoverageTargets.from_environment())
        except CollectionError as error:
            if error.code in {"rate_limit", "profile_changed"}:
                return Response(
                    {"success": False, "status": error.code, "detail": str(error)},
                    status=429 if error.code == "rate_limit" else 409,
                )
            raise
        if subscription is None:
            return RecommendationView().get(request)
        # Collect now in the background instead of waiting for the daily refresh.
        start_collection_in_background()
        return Response({"success": True, **request_status(subscription)}, status=202)


class SearchStatusView(ResourceView):
    def get(self, request, request_id):
        subscription = SearchSubscription.objects.filter(
            pk=request_id, profile__user=request.user,
        ).select_related("request").first()
        if subscription is None:
            raise NotFound()
        if subscription.request.status == CollectionRequest.Status.PENDING:
            start_collection_in_background()  # picks up requests queued while nothing was running
        return Response({"success": True, **request_status(subscription)})


class LibraryView(ResourceView):
    """The student's Continue learning and Saved lists, plus counts. Kept across daily refreshes."""

    def get(self, request):
        return Response({"success": True, **library(request.user)})


class ActivityView(ResourceView):
    """save / unsave / start (Start learning or Continue) / complete for one resource."""

    def post(self, request, resource_id):
        action = request.data.get("action") if isinstance(request.data, dict) else None
        if set(request.data) != {"action"} or action not in ACTIONS:
            raise ValidationError({"action": [f"Use one of: {', '.join(ACTIONS)}."]})
        resource = Resource.objects.filter(pk=resource_id, latest_snapshot__isnull=False).first()
        if resource is None:
            raise NotFound()
        state = apply_action(request.user, resource, action)
        return Response({
            "success": True, "resource_id": str(resource.pk), "url": resource.url, **state_fields(state),
        })
