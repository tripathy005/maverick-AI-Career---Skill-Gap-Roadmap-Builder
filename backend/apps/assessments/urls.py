from django.urls import path

from .views import (
    AnswerView,
    AssessmentDetailView,
    DailyUsageView,
    GenerateView,
    GrowthView,
    HistoryView,
    OverviewView,
    ResultView,
    SubmitView,
)

urlpatterns = [
    path("generate/", GenerateView.as_view(), name="assessment-generate"),
    path("overview/", OverviewView.as_view(), name="assessment-overview"),
    path("<uuid:assessment_id>/answer/", AnswerView.as_view(), name="assessment-answer"),
    path("history/", HistoryView.as_view(), name="assessment-history"),
    path("growth/", GrowthView.as_view(), name="assessment-growth"),
    path("daily-usage/", DailyUsageView.as_view(), name="assessment-daily-usage"),
    path("<uuid:assessment_id>/", AssessmentDetailView.as_view(), name="assessment-detail"),
    path("<uuid:assessment_id>/submit/", SubmitView.as_view(), name="assessment-submit"),
    path("<uuid:assessment_id>/result/", ResultView.as_view(), name="assessment-result"),
]
