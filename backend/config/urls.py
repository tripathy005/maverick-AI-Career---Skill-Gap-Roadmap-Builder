"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
import os

from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/onboarding/", include("apps.onboarding.urls")),
    path("api/v1/resources/", include("apps.learning_resources.urls")),
    path("api/v1/jobs/", include("apps.job_opportunities.urls")),
    path("api/v1/assessments/", include("apps.assessments.urls")),
    path("api/v1/roadmaps/", include("apps.roadmaps.urls")),
    path("api/v1/", include("api.urls")),
]

if os.environ.get("DJANGO_SETTINGS_MODULE") != "config.settings.production":
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    ]
