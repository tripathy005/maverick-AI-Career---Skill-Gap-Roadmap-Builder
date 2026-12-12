from django.urls import path

from .views import JobDetail, JobList, SearchJobs, SearchStatus

urlpatterns = [
    path("", JobList.as_view(), name="job-list"),
    path("recommendations/", JobList.as_view(personalized=True), name="job-recommendations"),
    path("search/", SearchJobs.as_view(http_method_names=["post", "options"]), name="job-search"),
    path("search/<uuid:request_id>/", SearchStatus.as_view(), name="job-search-status"),
    path("<uuid:job_id>/", JobDetail.as_view(), name="job-detail"),
]

