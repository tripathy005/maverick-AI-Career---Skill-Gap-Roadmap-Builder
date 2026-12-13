from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from . import services
from .models import CheckpointProgress
from .progress import qualifying_days_by_checkpoint
from .serializers import CreateRoadmapSerializer, checkpoint_detail, enrollment_payload
from .skills import skill_gaps


class CreateThrottle(UserRateThrottle):
    scope = "roadmap_create"


def error_response(error_code, message, response_status):
    return Response({"success": False, "error_code": error_code, "message": message}, status=response_status)


def no_roadmap():
    return error_response("ROADMAP_NOT_FOUND", "You have not created a career roadmap yet.", status.HTTP_404_NOT_FOUND)


class RoadmapView(APIView):
    """Every lookup derives the student from the authenticated request; no student id is accepted."""

    permission_classes = [IsAuthenticated]


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Career Roadmap"])
class CreateRoadmapView(RoadmapView):
    throttle_classes = [UserRateThrottle, CreateThrottle]

    def post(self, request):
        serializer = CreateRoadmapSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            enrollment, created = services.create_or_get_roadmap(
                request.user, serializer.validated_data.get("target_role"),
            )
        except services.RoadmapRejected as rejection:
            return error_response(rejection.error_code, str(rejection), rejection.status)
        return Response(
            {"success": True, "created": created, **enrollment_payload(enrollment)},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Career Roadmap"])
class CurrentRoadmapView(RoadmapView):
    def get(self, request):
        enrollment = services.active_enrollment(request.user)
        if enrollment is None:
            return no_roadmap()
        return Response({"success": True, **enrollment_payload(enrollment)})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Career Roadmap"])
class CheckpointDetailView(RoadmapView):
    def get(self, request, checkpoint_id):
        enrollment = services.active_enrollment(request.user)
        row = None
        if enrollment is not None:
            row = (
                CheckpointProgress.objects.filter(enrollment=enrollment, checkpoint_id=checkpoint_id)
                .select_related("checkpoint").first()
            )
        if row is None:
            return error_response("NOT_FOUND", "Checkpoint not found.", status.HTTP_404_NOT_FOUND)
        days = qualifying_days_by_checkpoint(request.user, [row.checkpoint_id])
        return Response({"success": True, **checkpoint_detail(row, days)})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Career Roadmap"])
class SkillGapView(RoadmapView):
    def get(self, request):
        enrollment = services.active_enrollment(request.user)
        if enrollment is None:
            return no_roadmap()
        checkpoints = list(enrollment.template.checkpoints.order_by("order"))
        return Response({
            "success": True,
            "target_role": enrollment.role_key,
            "skills": skill_gaps(request.user, enrollment.role_key, checkpoints),
        })
