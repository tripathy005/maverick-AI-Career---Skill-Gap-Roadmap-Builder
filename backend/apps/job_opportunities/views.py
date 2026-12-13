from datetime import timedelta

from django.db.models import Exists, OuterRef
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from apps.learning_resources.provider import CollectionError, query_key

from .background import start_collection_in_background
from .models import JobRequest, JobSkill, JobSubscription
from .planning import declared_skills, eligible_profiles, requirements_key
from .provider import Settings
from .recommendations import available_jobs, coverage_count, job_match, ranked
from .requests import ACTIVE, represent, subscribe
from .serializers import JobFilters, job_data


def filter_jobs(rows, params, settings, now):
    filters = JobFilters(data=params)
    filters.is_valid(raise_exception=True)
    values = filters.validated_data
    for field, value in values.items():
        if field in {"title", "company", "location"}:
            rows = rows.filter(**{f"{field}__icontains": value})
        elif field in {"employment_type", "work_mode", "experience_level", "availability", "currency"}:
            rows = rows.filter(**{field: value})
        elif field == "skill":
            rows = rows.filter(Exists(JobSkill.objects.filter(job=OuterRef("pk"), skill=query_key(value))))
        elif field == "posted_since":
            rows = rows.filter(posted_at__date__gte=value)
        elif field == "freshness":
            lookup = "gte" if value == "fresh" else "lt"
            rows = rows.filter(**{f"last_collected_at__{lookup}": now - timedelta(hours=settings.freshness_hours)})
        elif field == "salary_period":
            rows = rows.filter(latest_snapshot__details__salary_period=value)
        elif field == "salary_min":
            rows = rows.filter(salary_max__gte=value)
        elif field == "salary_max":
            rows = rows.filter(salary_min__lte=value)
    return rows


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Jobs"])
class JobsView(APIView):
    permission_classes = [IsAuthenticated]

    def profile(self, request):
        return next(iter(eligible_profiles(user_id=request.user.pk)), None)

    def onboarding_required(self):
        return Response({"success": False, "status": "onboarding_required", "can_request_search": False}, status=409)


class JobList(JobsView):
    personalized = False

    def get(self, request):
        profile = self.profile(request)
        if not profile:
            return self.onboarding_required()
        return self.list_response(request, profile, Settings.load())

    def list_response(self, request, profile, settings):
        now = timezone.now()
        rows = filter_jobs(available_jobs(profile, now), request.query_params, settings, now)
        count = coverage_count(profile, settings, now)
        subscription = JobSubscription.objects.filter(
            profile=profile, request__key=requirements_key(profile, settings),
        ).select_related("request").order_by("-created_at", "-pk").first()
        pager = PageNumberPagination()
        if self.personalized:
            selection = pager.paginate_queryset(ranked(profile, rows, settings, now), request, view=self)
        else:
            selection = [(job, {}) for job in pager.paginate_queryset(
                rows.order_by("-last_collected_at", "pk"), request, view=self,
            )]
        response = pager.get_paginated_response([job_data(job, match, settings, now) for job, match in selection])
        response.data.update({
            "success": True, "status": "available" if count >= settings.minimum else "insufficient_results",
            "career_domain": profile.career_domain, "job_role": profile.target_job_role,
            "fresh_job_count": count, "minimum_fresh_jobs": settings.minimum,
            "can_request_search": count < settings.minimum and (not subscription or subscription.request.status not in ACTIVE),
            "collection_status": represent(subscription) if subscription else None,
        })
        return response


class JobDetail(JobsView):
    def get(self, request, job_id):
        profile = self.profile(request)
        if not profile:
            return self.onboarding_required()
        now = timezone.now()
        job = available_jobs(profile, now).filter(pk=job_id).first()
        if job is None:
            raise NotFound()
        _, match = job_match(
            profile, declared_skills(profile), job.latest_snapshot.details, job.employment_type, job.experience_level,
        )
        return Response(job_data(job, match, Settings.load(), now))


class SearchJobs(JobList):
    personalized = True

    def post(self, request):
        if request.data != {}:
            raise ValidationError({"detail": "Use an empty JSON object."})
        profile = self.profile(request)
        if not profile:
            return self.onboarding_required()
        settings = Settings.load()
        try:
            subscription = subscribe(profile, settings)
        except CollectionError as error:
            if error.code not in {"rate_limit", "profile_changed"}:
                raise
            return Response({"success": False, "status": error.code, "detail": str(error)},
                            status=429 if error.code == "rate_limit" else 409)
        if subscription is None:
            return self.list_response(request, profile, settings)
        # Run the queued search now, in the background; the client polls SearchStatus.
        start_collection_in_background()
        return Response({"success": True, **represent(subscription)}, status=202)


class SearchStatus(JobsView):
    def get(self, request, request_id):
        subscription = JobSubscription.objects.filter(pk=request_id, profile__user=request.user).select_related("request").first()
        if subscription is None:
            raise NotFound()
        if subscription.request.status == JobRequest.Status.PENDING:
            # A request queued while scraping was off (or after a restart) is picked up here,
            # so polling never waits on work that nothing is running.
            start_collection_in_background()
        return Response({"success": True, **represent(subscription)})

