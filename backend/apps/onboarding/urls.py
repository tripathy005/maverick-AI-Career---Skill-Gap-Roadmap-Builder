from django.urls import path

from .views import OptionsView, ProfileView

urlpatterns = [
    path("options/", OptionsView.as_view(), name="onboarding-options"),
    path("profile/", ProfileView.as_view(), name="onboarding-profile"),
]
