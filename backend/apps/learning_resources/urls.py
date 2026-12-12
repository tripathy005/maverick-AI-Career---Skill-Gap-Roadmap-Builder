from django.urls import path

from .views import RecommendationView

urlpatterns = [
    path("videos/", RecommendationView.as_view(kind="video"), name="learning-videos"),
    path("courses/", RecommendationView.as_view(kind="course"), name="learning-courses"),
    path("recommendations/", RecommendationView.as_view(), name="learning-recommendations"),
]
