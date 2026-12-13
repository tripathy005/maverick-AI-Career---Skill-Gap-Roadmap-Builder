from decimal import Decimal
from time import monotonic
from uuid import uuid4

from django.db.models import Avg, Count, Max, Sum
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.onboarding.models import OnboardingProfile
from apps.roadmaps import services as roadmap_services

from . import generation, policy, scoring
from .models import Assessment, AssessmentResult, CareerGrowth, GrowthHistory
from .serializers import (
    ROLE_LABELS,
    AnswerQuestionSerializer,
    GenerateSerializer,
    SubmitSerializer,
    assessment_detail,
    assessment_result,
    history_item,
    result_summary,
    revealed_answer,
)


class GenerateThrottle(UserRateThrottle):
    scope = "assessment_generate"


class SubmitThrottle(UserRateThrottle):
    scope = "assessment_submit"


class HistoryPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class AnswerThrottle(UserRateThrottle):
    scope = "assessment_answer"


OVERVIEW_HISTORY_LIMIT = 50


def start_eligibility(user, usage, active):
    """Whether a new assessment can start now, and the active checkpoint it would cover.

    Mirrors the checks in generation.generate_assessment so the page can explain a disabled
    Start button; generation still enforces every rule itself.
    """
    profile = OnboardingProfile.objects.filter(user=user, completed=True).first()
    if profile is None:
        return {"can_start": False, "blocked_reason": "ONBOARDING_REQUIRED", "target_role": None,
                "target_role_label": "", "checkpoint": None, "next_difficulty": None}
    role = profile.target_job_role
    plan = policy.plan_next_assessment(user, role)
    data = {
        "target_role": role,
        "target_role_label": ROLE_LABELS.get(role, ""),
        "checkpoint": None,
        "next_difficulty": {"level": plan.level, "label": plan.label},
        "blocked_reason": None,
    }
    try:
        _, progress = roadmap_services.active_checkpoint(user, role)
        data["checkpoint"] = {
            "checkpoint_id": progress.checkpoint_id,
            "title": progress.checkpoint.title,
            "topics": list(progress.checkpoint.topics),
            "skills": list(progress.checkpoint.related_skill_keys),
        }
    except roadmap_services.RoadmapRejected as rejection:
        data["blocked_reason"] = rejection.error_code
    if data["blocked_reason"] is None and active is None and usage["tests_remaining"] == 0:
        data["blocked_reason"] = "DAILY_ASSESSMENT_LIMIT_REACHED"
    data["can_start"] = data["blocked_reason"] is None and active is None
    return data


def error_response(error_code, message, response_status, **extra):
    return Response({"success": False, "error_code": error_code, "message": message, **extra}, status=response_status)


def not_found():
    return error_response("NOT_FOUND", "Assessment not found.", status.HTTP_404_NOT_FOUND)


def owned_assessment(request, assessment_id, *related):
    """Every lookup is scoped to the authenticated student; other students' ids return 404."""
    return (
        Assessment.objects.filter(pk=assessment_id, student=request.user)
        .select_related("checkpoint").prefetch_related(*related).first()
    )


class AssessmentView(APIView):
    permission_classes = [IsAuthenticated]


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class GenerateView(AssessmentView):
    throttle_classes = [UserRateThrottle, GenerateThrottle]

    def dispatch(self, request, *args, **kwargs):
        started = monotonic()
        correlation_id = uuid4().hex
        token = generation.request_id.set(correlation_id)
        try:
            response = super().dispatch(request, *args, **kwargs)
            response.setdefault("X-Request-ID", correlation_id)
            return response
        finally:
            generation.log_timing("api", started)
            generation.request_id.reset(token)

    def perform_authentication(self, request):
        started = monotonic()
        try:
            super().perform_authentication(request)
        finally:
            generation.log_timing("authentication", started)

    def post(self, request):
        serializer = GenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            assessment = generation.generate_assessment(request.user, serializer.validated_data.get("target_role"))
        except generation.GenerationRejected as rejection:
            return error_response(rejection.error_code, str(rejection), rejection.status, **rejection.extra)
        assessment = owned_assessment(request, assessment.pk, "questions")
        return Response(
            {"success": True, **assessment_detail(assessment), "daily_usage": policy.daily_usage(request.user)},
            status=status.HTTP_201_CREATED,
        )


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class AssessmentDetailView(AssessmentView):
    def get(self, request, assessment_id):
        assessment = owned_assessment(request, assessment_id, "questions", "answers")
        if assessment is None:
            return not_found()
        scoring.expire_if_needed(assessment)
        return Response({"success": True, **assessment_detail(assessment)})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class SubmitView(AssessmentView):
    throttle_classes = [UserRateThrottle, SubmitThrottle]

    def post(self, request, assessment_id):
        serializer = SubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            scoring.submit_assessment(request.user, assessment_id, serializer.validated_data["answers"])
        except scoring.SubmissionRejected as rejection:
            extra = {"errors": rejection.errors} if rejection.errors else {}
            return error_response(rejection.error_code, str(rejection), rejection.status, **extra)
        assessment = owned_assessment(request, assessment_id, "questions", "answers")
        return Response({"success": True, **assessment_result(assessment)})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class AnswerView(AssessmentView):
    """Answer one question. The answer is locked and that question's result is returned."""

    throttle_classes = [UserRateThrottle, AnswerThrottle]

    def post(self, request, assessment_id):
        serializer = AnswerQuestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            assessment, question, answer = scoring.answer_question(
                request.user, assessment_id,
                serializer.validated_data["question_id"], serializer.validated_data["selected_answer"],
            )
        except scoring.SubmissionRejected as rejection:
            extra = {"errors": rejection.errors} if rejection.errors else {}
            return error_response(rejection.error_code, str(rejection), rejection.status, **extra)
        completed = assessment.status == Assessment.Status.COMPLETED
        return Response({
            "success": True,
            "assessment_id": str(assessment.id),
            "question_id": str(question.id),
            **revealed_answer(question, answer),
            "answered_count": assessment.answers.count(),
            "total_questions": assessment.total_questions,
            "status": assessment.status,
            "result": result_summary(AssessmentResult.objects.get(assessment=assessment)) if completed else None,
        })


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class OverviewView(AssessmentView):
    """Everything the assessments page needs in one call: stats, start eligibility and history."""

    def get(self, request):
        user = request.user
        now = timezone.now()
        Assessment.objects.filter(
            student=user, status=Assessment.Status.IN_PROGRESS, expires_at__lte=now,
        ).update(status=Assessment.Status.EXPIRED)
        totals = AssessmentResult.objects.filter(assessment__student=user).aggregate(
            count=Count("pk"), average=Avg("score_percentage"), best=Max("score_percentage"),
        )
        in_progress = Assessment.objects.filter(student=user, status=Assessment.Status.IN_PROGRESS)
        active = in_progress.order_by("-created_at").first()
        usage = policy.daily_usage(user)
        growth = CareerGrowth.objects.filter(student=user).first()
        recent = (
            Assessment.objects.filter(student=user).select_related("result", "checkpoint")
            .order_by("-created_at")[:OVERVIEW_HISTORY_LIMIT]
        )
        return Response({
            "success": True,
            **start_eligibility(user, usage, active),
            "stats": {
                "completed": totals["count"],
                "average_score": (
                    totals["average"].quantize(Decimal("0.01")) if totals["average"] is not None else None
                ),
                "best_score": totals["best"],
                "in_progress": in_progress.count(),
            },
            "career_growth_score": growth.score if growth else Decimal("0.00"),
            "daily_usage": usage,
            "active_assessment_id": str(active.id) if active else None,
            "history": [history_item(item) for item in recent],
        })


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class ResultView(AssessmentView):
    def get(self, request, assessment_id):
        assessment = owned_assessment(request, assessment_id, "questions", "answers")
        if assessment is None:
            return not_found()
        if assessment.status != Assessment.Status.COMPLETED:
            scoring.expire_if_needed(assessment)
            return error_response(
                "NOT_SUBMITTED", "Results are available after the assessment is submitted.",
                status.HTTP_409_CONFLICT, status=assessment.status,
            )
        assessment = Assessment.objects.select_related("result", "checkpoint").prefetch_related("questions", "answers").get(
            pk=assessment.pk,
        )
        return Response({"success": True, **assessment_result(assessment)})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class HistoryView(AssessmentView):
    def get(self, request):
        now = timezone.now()
        Assessment.objects.filter(
            student=request.user, status=Assessment.Status.IN_PROGRESS, expires_at__lte=now,
        ).update(status=Assessment.Status.EXPIRED)
        queryset = (
            Assessment.objects.filter(student=request.user).select_related("result", "checkpoint").order_by("-created_at")
        )
        paginator = HistoryPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        response = paginator.get_paginated_response([history_item(item) for item in page])
        response.data = {"success": True, **response.data}
        return response


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class GrowthView(AssessmentView):
    def get(self, request):
        growth = CareerGrowth.objects.filter(student=request.user).first()
        history = GrowthHistory.objects.filter(student=request.user)
        recent = list(history.order_by("-created_at", "-pk")[:10])
        totals = history.aggregate(points=Sum("growth_points"), count=Count("pk"))
        by_role = (
            history.values("target_role").annotate(points=Sum("growth_points"), count=Count("pk")).order_by("target_role")
        )
        return Response({
            "success": True,
            "career_growth_score": growth.score if growth else Decimal("0.00"),
            "max_score": 100,
            "previous_score": recent[0].previous_score if recent else Decimal("0.00"),
            "total_growth_points_earned": totals["points"] or Decimal("0.00"),
            "assessment_count": totals["count"],
            "updated_at": growth.updated_at if growth else None,
            "by_role": [
                {
                    "target_role": row["target_role"],
                    "target_role_label": ROLE_LABELS.get(row["target_role"], ""),
                    "growth_points_earned": row["points"],
                    "assessment_count": row["count"],
                }
                for row in by_role
            ],
            "recent_history": [
                {
                    "assessment_id": str(entry.assessment_id),
                    "target_role": entry.target_role,
                    "previous_score": entry.previous_score,
                    "growth_points": entry.growth_points,
                    "new_score": entry.new_score,
                    "created_at": entry.created_at,
                }
                for entry in recent
            ],
        })


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Assessments"])
class DailyUsageView(AssessmentView):
    def get(self, request):
        return Response({"success": True, **policy.daily_usage(request.user)})
