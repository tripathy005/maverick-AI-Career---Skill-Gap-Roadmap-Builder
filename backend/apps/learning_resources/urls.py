from django.urls import path

from .views import ActivityView, LibraryView, RecommendationView, SearchStatusView, SearchView

urlpatterns = [
    path("library/", LibraryView.as_view(), name="learning-library"),
    path("<uuid:resource_id>/activity/", ActivityView.as_view(), name="learning-activity"),
    path("search/", SearchView.as_view(), name="learning-search"),
    path("search/<uuid:request_id>/", SearchStatusView.as_view(), name="learning-search-status"),
    path("videos/", RecommendationView.as_view(kind="video"), name="learning-videos"),
    path("courses/", RecommendationView.as_view(kind="course"), name="learning-courses"),
    path("recommendations/", RecommendationView.as_view(), name="learning-recommendations"),
]
