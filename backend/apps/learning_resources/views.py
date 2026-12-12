from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.onboarding.models import OnboardingProfile

from .models import CollectionRun, ProfilePublication, ProfileResult, Recommendation
from .personalization import TECHNICAL_TERMS
from .provider import query_key


@method_decorator(never_cache, name="dispatch")
class RecommendationView(APIView):
    permission_classes = [IsAuthenticated]
    kind = None

    def get(self, request):
        params = request.query_params
        for name, choices in (
            ("difficulty", {"beginner", "intermediate", "advanced", "unknown"}),
            ("pricing", {"free", "paid", "unknown"}),
        ):
            if name in params and params[name] not in choices:
                raise ValidationError({name: ["Unsupported filter value."]})
        skill = params.get("skill")
        if skill is not None and (not skill.strip() or len(skill) > 80):
            raise ValidationError({"skill": ["Provide a skill name of up to 80 characters."]})
        profile = OnboardingProfile.objects.filter(user=request.user, completed=True).first()
        publication = (
            ProfilePublication.objects.select_related("result__run").filter(
                profile=profile, result__run__status=CollectionRun.Status.PUBLISHED,
            ).first() if profile else None
        )
        if publication is None:
            insufficient = profile is not None and ProfileResult.objects.filter(
                profile=profile, profile_updated_at=profile.updated_at, insufficient=True,
                run__status=CollectionRun.Status.INCOMPLETE,
            ).exists()
            return Response({
                "success": True, "status": "insufficient_resources" if insufficient else "pending",
                "dataset_version": None, "last_successful_refresh": None, "stale": False,
                "count": 0, "next": None, "previous": None, "results": [],
            })

        result = publication.result
        run = result.run
        rows = Recommendation.objects.filter(result=result).select_related("snapshot__resource")
        if self.kind:
            rows = rows.filter(snapshot__resource__kind=self.kind)
        for name in ("difficulty", "pricing"):
            if name in params:
                rows = rows.filter(**{f"snapshot__metadata__{name}": params[name]})
        if skill is not None:
            term = TECHNICAL_TERMS.get(query_key(skill))
            rows = rows.filter(matched_skills__contains=[term]) if term else rows.none()
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        response = paginator.get_paginated_response([self.represent(row) for row in page])
        response.data.update({
            "success": True, "status": "available", "dataset_version": str(run.pk),
            "last_successful_refresh": run.finished_at, "stale": profile.updated_at != result.profile_updated_at,
        })
        return response

    @staticmethod
    def represent(recommendation):
        snapshot = recommendation.snapshot
        resource = snapshot.resource
        return {
            "id": str(resource.pk), "type": resource.kind, "platform": resource.platform,
            "external_id": resource.external_id, "url": resource.url,
            **snapshot.metadata, "matched_skills": recommendation.matched_skills,
        }
