from django.urls import path

from .document_views import (
    CertificateDetailView,
    CertificateDownloadView,
    CertificateListView,
    ResumeDownloadView,
    ResumeView,
)
from .views import OptionsView, ProfileView

urlpatterns = [
    path("options/", OptionsView.as_view(), name="onboarding-options"),
    path("profile/", ProfileView.as_view(), name="onboarding-profile"),
    path("resume/", ResumeView.as_view(), name="onboarding-resume"),
    path("resume/download/", ResumeDownloadView.as_view(), name="onboarding-resume-download"),
    path("certificates/", CertificateListView.as_view(), name="onboarding-certificates"),
    path("certificates/<uuid:certificate_id>/", CertificateDetailView.as_view(), name="onboarding-certificate"),
    path(
        "certificates/<uuid:certificate_id>/download/",
        CertificateDownloadView.as_view(),
        name="onboarding-certificate-download",
    ),
]
